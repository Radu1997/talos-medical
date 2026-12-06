def message_ack(digest, acknowledged):
    return {"digest": digest, "status": "acknowledged" if acknowledged else "open"}
