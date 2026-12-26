from sqlalchemy import create_engine 
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.orm import Mapped, mapped_column
from pgvector.sqlalchemy import Vector

engine = create_engine("postgresql+psycopg://storyforge:localdev@localhost:5433/storyforge")

class Base(DeclarativeBase):
    pass

class Script(Base):
    __tablename__ = "scripts"

    id: Mapped[int] = mapped_column(primary_key=True)
    channel: Mapped[str]
    idea: Mapped[str]
    content: Mapped[str]
    embedding = mapped_column(Vector(384))
