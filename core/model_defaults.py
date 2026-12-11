"""Default agent models, kept in one place.

The conversation store and the Antigravity runtime both read these, so a new
conversation never starts on a model the runtime has already moved away from
(11 Dec 2026: new chats started on Gemini 3.8 Flash while Eos's own default was
Gemini 4 Argon).
"""

ANTIGRAVITY_DEFAULT_MODEL = "gemini-4-argon-medium"
ANTIGRAVITY_DEFAULT_EFFORT = "medium"
