CRITERIA_TREE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "insurance_name": {"type": "string"},
        "rules": {"$ref": "#/$defs/rule_node"},
    },
    "required": ["title", "insurance_name", "rules"],
    "additionalProperties": False,
    "$defs": {
        "rule_node": {
            "type": "object",
            "properties": {
                "rule_id": {"type": "string"},
                "rule_text": {"type": "string"},
                "operator": {"type": "string", "enum": ["AND", "OR"]},
                "rules": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/rule_node"},
                },
            },
            "required": ["rule_id", "rule_text"],
            "additionalProperties": False,
        }
    },
}

OPENAI_RESPONSE_SCHEMA = {
    "name": "criteria_tree",
    "strict": True,
    "schema": {
        "type": "object",
        "properties": {
            "title": {"type": "string"},
            "insurance_name": {"type": "string"},
            "rules": {"$ref": "#/$defs/rule_node"},
        },
        "required": ["title", "insurance_name", "rules"],
        "additionalProperties": False,
        "$defs": {
            "rule_node": {
                "type": "object",
                "properties": {
                    "rule_id": {"type": "string"},
                    "rule_text": {"type": "string"},
                    "operator": {
                        "type": ["string", "null"],
                        "enum": ["AND", "OR", None],
                    },
                    "rules": {
                        "anyOf": [
                            {
                                "type": "array",
                                "items": {"$ref": "#/$defs/rule_node"},
                            },
                            {"type": "null"},
                        ]
                    },
                },
                "required": ["rule_id", "rule_text", "operator", "rules"],
                "additionalProperties": False,
            }
        },
    },
}
