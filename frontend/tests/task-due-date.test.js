import assert from 'node:assert/strict'
import test from 'node:test'
import { isTaskDueDateDisabled } from '../src/constants/tasks.js'

test('北京时间跨午夜后，日历和提交都只允许已完成任务使用昨天的日期', () => {
  const beforeMidnight = new Date('2026-11-18T15:59:59.999Z')
  const midnight = new Date('2026-11-18T16:00:00Z')
  for (const value of ['2026-11-18', new Date(2026, 10, 18)]) {
    for (const status of ['todo', 'in_progress']) {
      assert.equal(isTaskDueDateDisabled(status, value, beforeMidnight), false)
      assert.equal(isTaskDueDateDisabled(status, value, midnight), true)
    }
    assert.equal(isTaskDueDateDisabled('done', value, midnight), false)
  }
})

test('所有初始状态都允许今天、未来或留空', () => {
  const now = new Date('2026-11-19T11:30:00Z')
  for (const status of ['todo', 'in_progress', 'done']) {
    for (const value of ['2026-11-19', '2026-11-20', null]) {
      assert.equal(isTaskDueDateDisabled(status, value, now), false)
    }
  }
})
