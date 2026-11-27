from sqlalchemy import Table
from app.db.base import Base
from app.db.proposals_v7 import columns
from app.models.identity import TABLE_OPTIONS


class Proposal(Base):
    __table__ = Table("agent_proposals", Base.metadata, *columns("agent_proposals"), **TABLE_OPTIONS)


class ProposalEvent(Base):
    __table__ = Table("agent_proposal_events", Base.metadata, *columns("agent_proposal_events"), **TABLE_OPTIONS)
