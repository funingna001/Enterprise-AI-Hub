from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """所有业务模型共用的基类，metadata 保存表结构定义。"""
