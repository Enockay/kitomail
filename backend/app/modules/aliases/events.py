ALIAS_CHANGED = "alias.changed"    # {"alias_id"}  created or destinations changed: write it to the engine
ALIAS_DELETED = "alias.deleted"    # {"alias_id", "engine_ref"}  remove from the engine, then the row
