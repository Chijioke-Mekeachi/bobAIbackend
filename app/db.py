from motor.motor_asyncio import AsyncIOMotorClient
from .config import get_settings
client = None
database = None

async def connect_db():
    global client, database
    s = get_settings(); client = AsyncIOMotorClient(s.mongodb_uri, serverSelectionTimeoutMS=5000)
    database = client[s.mongodb_database]
    await client.admin.command("ping")
    await create_indexes()

async def close_db():
    global client, database
    if client: client.close()
    client = None; database = None

async def create_indexes():
    await database.conversations.create_index([("businessId", 1), ("updatedAt", -1)])
    await database.messages.create_index([("conversationId", 1), ("clientMessageId", 1)], unique=True)
    await database.messages.create_index([("conversationId", 1), ("createdAt", 1)])
    await database.resources.create_index([("businessId", 1), ("resourceId", 1)], unique=True)
    await database.resources.create_index([("businessId", 1), ("status", 1)])
    await database.findings.create_index([("conversationId", 1), ("businessId", 1), ("findingId", 1)])
    await database.briefs.create_index([("conversationId", 1), ("businessId", 1), ("version", -1)])
    await database.runs.create_index("runId", unique=True)
    await database.runs.create_index([("conversationId", 1), ("status", 1)])
    await database.projects.create_index([("businessId", 1), ("briefId", 1), ("version", 1)], unique=True)
    await database.ai_tokens.create_index("jti", unique=True)
    await database.ai_tokens.create_index("expiresAt", expireAfterSeconds=0)
    await database.resources.create_index("expiresAt", expireAfterSeconds=0)
