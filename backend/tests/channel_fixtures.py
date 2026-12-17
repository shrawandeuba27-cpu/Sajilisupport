"""Payloads shaped like the ones Meta documents. Names and numbers are made up."""

WHATSAPP_TEXT = {
    "object": "whatsapp_business_account",
    "entry": [{"id": "WABA1", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp",
        "metadata": {"display_phone_number": "9779800000000", "phone_number_id": "PN1"},
        "contacts": [{"profile": {"name": "Sita Rai"}, "wa_id": "9779811111111"}],
        "messages": [{"from": "9779811111111", "id": "wamid.AAA", "timestamp": "1763000000",
                      "type": "text", "text": {"body": "order aayena 6 din vaisakyo"}}]}}]}],
}

WHATSAPP_STATUS_ONLY = {
    "object": "whatsapp_business_account",
    "entry": [{"id": "WABA1", "changes": [{"field": "messages", "value": {
        "messaging_product": "whatsapp", "metadata": {"phone_number_id": "PN1"},
        "statuses": [{"id": "wamid.OUT", "status": "delivered", "timestamp": "1763000100"}]}}]}],
}

WHATSAPP_IMAGE = {
    "object": "whatsapp_business_account",
    "entry": [{"id": "WABA1", "changes": [{"field": "messages", "value": {
        "metadata": {"phone_number_id": "PN1"}, "contacts": [{"profile": {"name": "Sita Rai"}, "wa_id": "9779811111111"}],
        "messages": [{"from": "9779811111111", "id": "wamid.IMG", "timestamp": "1763000200", "type": "image",
                      "image": {"id": "m1", "caption": "yo product damaged cha"}}]}}]}],
}

MESSENGER_DM = {
    "object": "page",
    "entry": [{"id": "PAGE1", "time": 1763000000000, "messaging": [
        {"sender": {"id": "PSID1"}, "recipient": {"id": "PAGE1"}, "timestamp": 1763000000000,
         "message": {"mid": "m_AAA", "text": "refund kahile aaucha?"}},
        {"sender": {"id": "PAGE1"}, "recipient": {"id": "PSID1"}, "timestamp": 1763000001000,
         "message": {"mid": "m_ECHO", "text": "our own reply", "is_echo": True}}]}],
}

FACEBOOK_COMMENT = {
    "object": "page",
    "entry": [{"id": "PAGE1", "time": 1763000300, "changes": [
        {"field": "feed", "value": {"item": "comment", "verb": "add", "comment_id": "C1", "post_id": "P1",
                                    "message": "scam jastai lagyo, paisa katyo", "from": {"id": "U9", "name": "Ram K"}}},
        {"field": "feed", "value": {"item": "comment", "verb": "add", "comment_id": "C2", "post_id": "P1",
                                    "message": "thanks for the reply", "from": {"id": "PAGE1", "name": "Shop"}}},
        {"field": "feed", "value": {"item": "post", "verb": "add", "post_id": "P2", "message": "new post"}}]}],
}

INSTAGRAM_DM = {
    "object": "instagram",
    "entry": [{"id": "IG1", "time": 1763000000, "messaging": [
        {"sender": {"id": "IGSID1"}, "recipient": {"id": "IG1"}, "timestamp": 1763000000000,
         "message": {"mid": "ig_m1", "text": "size 41 cha?", "attachments": [{"type": "image"}]}}]}],
}

INSTAGRAM_COMMENT = {
    "object": "instagram",
    "entry": [{"id": "IG1", "time": 1763000400, "changes": [
        {"field": "comments", "value": {"id": "IGC1", "text": "price kati?", "from": {"id": "IGSID2", "username": "hari.n"},
                                        "media": {"id": "MEDIA1"}}}]}],
}
