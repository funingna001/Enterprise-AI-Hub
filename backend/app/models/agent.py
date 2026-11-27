from sqlalchemy import Table
from app.db.base import Base
from app.db.agent_v6 import columns
from app.models.identity import TABLE_OPTIONS


class AgentRun(Base):
    __table__ = Table("agent_runs", Base.metadata, *columns("agent_runs"), **TABLE_OPTIONS)


class AgentStep(Base):
    __table__ = Table("agent_steps", Base.metadata, *columns("agent_steps"), **TABLE_OPTIONS)
