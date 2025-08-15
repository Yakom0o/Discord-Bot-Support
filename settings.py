import os
from dotenv import load_dotenv

load_dotenv()

TOKEN = os.getenv('DISCORD_TOKEN')

GUILD_ID = int(os.getenv('GUILD_ID', 0))

VERIFY_ROLE_IDS = [int(id) for id in os.getenv('VERIFY_ROLE_IDS', '').split(',') if id]

SUPPORT_ROLE_ID = int(os.getenv('SUPPORT_ROLE_ID', 0))

SUPPORT_VOICE_CHANNELS = [int(id) for id in os.getenv('SUPPORT_VOICE_CHANNELS', '').split(',') if id]

DB_PATH = "./db_user/users.db"

EMBED_COLOR = None

BUTTON_MALE = "verify_male"
BUTTON_FEMALE = "verify_female"
BUTTON_REJECT = "verify_reject"
BUTTON_ALT = "verify_alt"
BUTTON_FEEDBACK = "verify_feedback"
BUTTON_ADD_TWIN = "twin_add"
BUTTON_REMOVE_TWIN = "twin_remove"
BUTTON_BACK = "twin_back"

SERVER_NAME = os.getenv('SERVER_NAME', 'Haunt')

MALE_ROLE_ID = int(os.getenv('MALE_ROLE_ID', 0))
FEMALE_ROLE_ID = int(os.getenv('FEMALE_ROLE_ID', 0))
REJECTED_ROLE_ID = int(os.getenv('REJECTED_ROLE_ID', 0))
ALT_ROLE_ID = int(os.getenv('ALT_ROLE_ID', 0))

REMOVE_ROLE_ID = int(os.getenv('REMOVE_ROLE_ID', 0))

LOG_CHANNEL_ID = int(os.getenv('LOG_CHANNEL_ID', 0))

FEEDBACK_CHANNEL_ID = int(os.getenv('FEEDBACK_CHANNEL_ID', 0)) 