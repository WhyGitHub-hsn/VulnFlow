"""工单编号分配（T028 / research D-09）：计数器行锁，连续、不跳号、不复用。

使用 PostgreSQL upsert：计数器行缺失时原子创建（自愈），存在时行锁自增。
"""

import uuid

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session as DBSession

from app.models import ProjectCounter


def allocate_seq(db: DBSession, project_id: uuid.UUID) -> int:
    """事务内原子分配项目内自增编号；调用方在同一事务中插入工单后提交。

    返回值为分配出的编号：新计数器从 1 开始；已存在则 next_seq 自增后取 old 值。
    """
    stmt = (
        pg_insert(ProjectCounter)
        .values(project_id=project_id, next_seq=2)
        .on_conflict_do_update(
            index_elements=[ProjectCounter.project_id],
            set_={"next_seq": ProjectCounter.next_seq + 1},
        )
        .returning(ProjectCounter.next_seq)
    )
    new_value = db.execute(stmt).scalar_one()
    return int(new_value) - 1
