import asyncio
from db_user.db_init import init_db

if __name__ == "__main__":
    print("Initializing database...")
    asyncio.run(init_db())
    print("Database initialization complete.") 