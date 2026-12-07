"""按登录会话和运行用途注入查询工具或创建提议工具。"""

import asyncio
from contextlib import contextmanager
from time import monotonic
from uuid import uuid4

import httpx
from agentcore import AsyncTool, ChatCompletionsAdapter, ToolArguments, ToolRegistry, run_agent
from fastapi import HTTPException

from app.core.security import utc_now
from app.models.agent import AgentRun, AgentStep
from app.schemas.agent import CreateProposalArguments, TaskQuery
from app.schemas.agent_proposal import Create, Submit
from app.services import agent, agent_proposals, agent_tools, identity, tasks


class HistoryChanged(Exception):
    """本次会话现在能查到的内容与已发给模型的结果不同。"""


class TaskRun:
    def __init__(self, factory, token, run_id, model, settings, question):
        self.factory = factory
        self.token = token
        self.run_id = run_id
        self.model = model
        self.settings = settings
        self.question = question
        self.observations = []
        self.error = None
        self.create_intent = None

    @contextmanager
    def authorized(self):
        # 每次重新开事务，才能看到上次模型等待期间发生的退出、调岗和任务转交。
        with self.factory() as session:
            actor, _ = identity.authenticate(session, self.token, lock=True)
            record = agent.owned(session, actor, self.run_id, lock=True)
            if record.state not in agent.ACTIVE:
                raise ValueError("执行已结束")
            if (utc_now() - record.started_at).total_seconds() >= agent.TIMEOUT_SECONDS:
                raise TimeoutError
            if record.task_id is not None:
                tasks.get_task(session, actor, record.task_id)
            yield session, actor, record

    def start(self):
        with self.authorized() as (session, _, record):
            remaining = agent.TIMEOUT_SECONDS - (utc_now() - record.started_at).total_seconds()
            record.state = "running"
            session.commit()
            return max(0, remaining), record.task_id

    def registry(self, task_id, purpose="query"):
        registry = ToolRegistry()
        if purpose == "create_proposal":
            async def prepare(args, *, remaining_seconds):
                intent = Create(operation="create", **args.model_dump())
                if self.create_intent is not None and self.create_intent != intent:
                    self.error = "同一次运行生成了不同的创建参数，请重新生成预览"
                    raise ValueError(self.error)
                self.create_intent = intent
                return {"status": "awaiting_preview"}

            registry.register(AsyncTool("propose_task_create", "从用户描述提取创建任务的字段，生成待本人确认的预览。",
                                        CreateProposalArguments, prepare))
            return registry

        def register(name, description, parameters):
            def read(args):
                with self.authorized() as (session, actor, record):
                    if name == "knowledge_search":
                        request_id = str(uuid4())
                        # 问题和任务取自用户提交的运行，模型只选择工具，不能指定其他任务或回执。
                        arguments = {"task_id": record.task_id, "question": self.question, "request_id": request_id}
                        result = agent_tools.invoke(name, arguments, session, actor, self.token, self.settings)
                        return {"request_id": request_id}, result
                    summary = {"arguments": args.model_dump()}
                    return summary, agent_tools.read_result(name, summary, session, actor, record.task_id)

            async def invoke(args, *, remaining_seconds):
                try:
                    summary, result = await asyncio.to_thread(read, args)
                except HTTPException as error:
                    self.error = error.detail
                    raise
                self.observations.append((name, summary, result))
                return result

            registry.register(AsyncTool(name, description, parameters, invoke))

        if task_id is not None:
            register("knowledge_search", "按用户原问题查询所选任务的关联资料，返回原文摘录和引用。", ToolArguments)
        else:
            register("my_tasks", "查询当前登录人负责的未归档待办，按任务编号升序返回。", TaskQuery)
            register("task_stats", "按状态统计当前登录人可见的全部未归档任务。", ToolArguments)
        return registry

    def check_history(self):
        with self.authorized() as (session, actor, record):
            # 多轮消息会携带之前的查询结果，转交或撤权后不能把旧内容再次发送给模型。
            for name, summary, previous in self.observations:
                current = agent_tools.read_result(name, summary, session, actor, record.task_id)
                if current != previous:
                    raise HistoryChanged

    async def complete(self, messages, tools, *, remaining_seconds):
        deadline = monotonic() + remaining_seconds
        try:
            await asyncio.to_thread(self.check_history)
        except HistoryChanged:
            self.error = "任务或访问范围已变化，请重新提问"
            raise
        except HTTPException as error:
            self.error = error.detail
            raise
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError
        return await self.model.complete(messages, tools, remaining_seconds=remaining)

    def finish(self, state, error, steps):
        with self.factory() as session:
            record = session.get(AgentRun, self.run_id, with_for_update=True)
            if record is None or record.state not in agent.ACTIVE:
                return
            if (utc_now() - record.started_at).total_seconds() >= agent.TIMEOUT_SECONDS:
                state, error = "timeout", "执行超时"
            # 仅发布已完成的步骤。保存任务筛选参数或知识查询编号，读取时按当前权限取结果。
            completed = (s for s in steps if s.kind == "tool" and s.state == "completed")
            for ordinal, (step, (name, summary, _)) in enumerate(zip(completed, self.observations)):
                session.add(AgentStep(run_id=self.run_id, ordinal=ordinal, tool=name, state="completed",
                                      elapsed_ms=round(step.elapsed_ms), summary=summary))
            record.state, record.error = state, error
            session.commit()

    def publish_preview(self, steps):
        # 模型正常结束后才落库。提议、步骤与运行终态同事务提交，超时或取消可完整回滚。
        with self.authorized() as (session, actor, record):
            proposal = agent_proposals.submit_in_transaction(session, actor, Submit(
                request_id=uuid4(), intent=self.create_intent))
            elapsed = sum(s.elapsed_ms for s in steps if s.kind == "tool")
            session.add(AgentStep(run_id=self.run_id, ordinal=0, tool="propose_task_create", state="completed",
                                  elapsed_ms=round(elapsed), summary={"proposal_id": proposal.id}))
            if (utc_now() - record.started_at).total_seconds() >= agent.TIMEOUT_SECONDS:
                raise TimeoutError
            record.state = "completed"
            session.commit()


async def execute(factory, settings, token, run_id, question, purpose="query"):
    async with httpx.AsyncClient() as client:
        model = ChatCompletionsAdapter(client, url=str(settings.rag_chat_url), model=settings.rag_chat_model,
                                      api_key=settings.rag_chat_key, timeout_seconds=settings.rag_chat_timeout)
        run = TaskRun(factory, token, run_id, model, settings, question)
        steps = ()
        try:
            remaining, task_id = await asyncio.to_thread(run.start)
            result = await run_agent(question, run, run.registry(task_id, purpose), timeout_seconds=remaining)
            steps = result.steps
            if result.state == "completed" and run.create_intent is not None:
                await asyncio.to_thread(run.publish_preview, steps)
                return
            if result.state == "timeout":
                state, error = "timeout", "执行超时"
            elif result.state == "completed" and run.observations:
                state, error = "completed", None
            elif result.state == "completed":
                state, error = "failed", "模型没有调用所需的任务工具"
            else:
                state = "partial" if run.observations else "failed"
                error = run.error or f"查询未完成（{result.reason}）"
        except TimeoutError:
            state, error = "timeout", "执行超时"
        except agent_proposals.BUSINESS_ERRORS:
            state, error = "failed", "创建权限或任务字段无效，请核对后重新生成预览"
        except Exception:
            state, error = "failed", "无法执行查询，请检查会话和访问权限"
        await asyncio.to_thread(run.finish, state, error, steps)
