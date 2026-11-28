"""Database layer (MVC: Model infrastructure).

`base`     -> the declarative base every ORM entity inherits from.
`session`  -> engine, session factory and the FastAPI session dependency.
`seed`     -> demo data loader (`python -m app.database.seed`).

The SQL DDL for a fresh install lives in `database/schema.sql` at the project root.
"""
