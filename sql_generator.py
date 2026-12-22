
import json
import re

import sqlglot
from sqlglot import exp
from json_repair import repair_json
from pydantic import BaseModel, Field
from typing import List
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage


# 1. Structured output model
class SQLResponse(BaseModel):
    sql_query: str = ""
    explanation: str = ""
    tables_used: List[str] = Field(default_factory=list)
    conditions_applied: List[str] = Field(default_factory=list)


# 2. Model initialization
llm = ChatOpenAI(
    model="Qwen/Qwen3-0.6B",
    base_url="http://localhost:8000/v1",
    api_key="EMPTY",
    temperature=0,
    max_tokens=800,
    timeout=120
)


# 3. Ambiguous terms
AMBIGUOUS_TERMS = [
    "recent", "latest", "newest", "old", "recently"
]


# 4. Check requested columns
def check_requested_columns(schema, question):
    text = question.lower()

    available_columns = {
        col.lower()
        for columns in schema.values()
        for col in columns
    }

    date_hints = {
        r"\bborn\b|\bbirth\b": {
            "birth_date", "date_of_birth", "dob"
        },
        r"\bcreated\b|\bcreation date\b": {
            "created_at", "created_date"
        },
        r"\bupdated\b|\bmodified\b": {
            "updated_at", "updated_date"
        }
    }

    for pattern, possible_columns in date_hints.items():
        if re.search(pattern, text):
            if not available_columns.intersection(possible_columns):
                return False, "Required date information is missing from the schema."

    patterns = [
        r"\bwith\s+(?:their\s+)?([a-z_]+)\b",
        r"\bshow\s+(?:me\s+)?(?:the\s+)?([a-z_]+)\s+(?:of|for)\b",
        r"\bdisplay\s+(?:the\s+)?([a-z_]+)\b",
        r"\bget\s+(?:the\s+)?([a-z_]+)\b"
    ]

    ignored = {
        "all", "the", "users", "user", "their",
        "me", "of", "for", "data", "details"
    }

    candidates = set()

    for pattern in patterns:
        candidates.update(re.findall(pattern, text))

    unsupported = {
        word for word in candidates
        if word not in available_columns and word not in ignored
    }

    if unsupported:
        return False, (
            "Possible unsupported column(s): "
            + ", ".join(sorted(unsupported))
        )

    return True, "Requested columns appear valid."

# 4.5 Check requested table
def normalize_table_name(name):
    name = name.lower().strip()

    if name.endswith("ies"):
        return name[:-3] + "y"
    elif name.endswith("es"):
        return name[:-2]
    elif name.endswith("s"):
        return name[:-1]

    return name


def check_requested_table(schema, question):
    table_names = list(schema.keys())

    pattern = (
        r"\b(?:show|list|get|find|display|count|retrieve)"
        r"\s+(?:me\s+)?(?:all\s+|the\s+)?([a-z_]+)\b"
    )

    match = re.search(pattern, question.lower())

    if not match:
        return True, "No explicit table mismatch detected."

    requested_table = match.group(1)

    for table in table_names:
        if normalize_table_name(requested_table) == normalize_table_name(table):
            return True, "Requested table exists in the schema."

    return False, (
        f"Requested table '{requested_table}' does not exist "
        "in the provided database schema."
    )

# 5. Input guardrails
# 5. Input guardrails
def check_request(schema, question):

    if not schema:
        return {
            "allowed": False,
            "reason": "Database schema is missing. Please provide the schema."
        }

    words = question.lower().replace("?", "").replace(".", "").split()

    for term in AMBIGUOUS_TERMS:
        if term in words:
            return {
                "allowed": False,
                "reason": (
                    f"The term '{term}' is ambiguous. "
                    "Please clarify the intended meaning or time range."
                )
            }

    column_check, column_message = check_requested_columns(
        schema, question
    )

    if not column_check:
        return {
            "allowed": False,
            "reason": column_message
        }

    # Guardrail 4: Unknown requested table
    table_check, table_message = check_requested_table(
        schema, question
    )

    if not table_check:
        return {
            "allowed": False,
            "reason": table_message
        }

    return {
        "allowed": True,
        "reason": "Request passed all preliminary guardrails."
    }

# 6. SQL validation
def validate_sql(query, schema):
    try:
        parsed = sqlglot.parse(query, read="sqlite")

        if len(parsed) != 1 or parsed[0] is None:
            return False, "Only one SQL statement is allowed."

        tree = parsed[0]

        if not isinstance(tree, exp.Select):
            return False, "Only SELECT queries are allowed."

        allowed_tables = {
            table.lower(): {c.lower() for c in columns}
            for table, columns in schema.items()
        }

        tables = list(tree.find_all(exp.Table))

        if not tables:
            return False, "No valid table referenced."

        if any(t.db or t.catalog for t in tables):
            return False, "Qualified database names are not supported."

        alias_map = {}

        for table in tables:
            table_name = table.name.lower()

            if table_name not in allowed_tables:
                return False, f"Unknown table: {table_name}"

            alias = table.alias.lower() if table.alias else table_name

            if alias in alias_map:
                return False, f"Duplicate table alias: {alias}"

            alias_map[alias] = table_name

        for column in tree.find_all(exp.Column):
            column_name = column.name.lower()
            qualifier = column.table.lower()

            if column_name == "*":
                if qualifier and qualifier not in alias_map:
                    return False, f"Unknown table alias: {qualifier}"
                continue

            if qualifier:
                if qualifier not in alias_map:
                    return False, f"Unknown table alias: {qualifier}"

                actual_table = alias_map[qualifier]

                if column_name not in allowed_tables[actual_table]:
                    return False, f"Unknown column: {column_name} in {actual_table}"

            else:
                matches = [
                    table for table in set(alias_map.values())
                    if column_name in allowed_tables[table]
                ]

                if len(matches) == 0:
                    return False, f"Unknown column: {column_name}"

                if len(matches) > 1:
                    return False, f"Ambiguous column: {column_name}"

        return True, "SQL validation successful."

    except Exception as e:
        return False, f"Invalid SQL: {str(e)}"


# 7. Parse model response
def parse_sql_response(raw_response):
    text = raw_response.content

    text = re.sub(
        r"<think>.*?</think>",
        "",
        text,
        flags=re.DOTALL
    )

    match = re.search(r"\{.*\}", text, re.DOTALL)

    if not match:
        raise ValueError("No JSON object found")

    repaired = repair_json(match.group())
    data = json.loads(repaired)

    required_fields = [
        "sql_query",
        "explanation",
        "tables_used",
        "conditions_applied"
    ]

    if not all(field in data for field in required_fields):
        raise ValueError("Missing required JSON fields")

    for field in ["tables_used", "conditions_applied"]:
        if isinstance(data[field], str):
            data[field] = [data[field]] if data[field].strip() else []

        if not isinstance(data[field], list):
            raise ValueError(f"Invalid type for {field}")

    return SQLResponse.model_validate(data)


# 8. Extract SQL conditions
def extract_conditions(query):
    tree = sqlglot.parse_one(query, read="sqlite")

    conditions = []
    where_clause = tree.args.get("where")

    if where_clause:
        conditions.append(
            where_clause.this.sql(dialect="sqlite")
        )

    return conditions


# 9. Main SQL generation pipeline
def generate_sql(schema, question):

    check = check_request(schema, question)

    if not check["allowed"]:
        return SQLResponse(
            sql_query="",
            explanation=check["reason"],
            tables_used=[],
            conditions_applied=[]
        )

    system_prompt = """
    You are a Text-to-SQL assistant.

    Rules:
    1. Use only the supplied database schema.
    2. Never invent tables or columns.
    3. Generate only SELECT queries.
    4. Return valid JSON only.
    5. Include exactly four fields:
       sql_query, explanation, tables_used, conditions_applied.
    6. Both tables_used and conditions_applied must be arrays.
    """

    user_prompt = f"""
    Schema: {json.dumps(schema)}
    Request: {question}
    """

    raw_response = llm.invoke([
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt)
    ])

    output = parse_sql_response(raw_response)

    if not output.sql_query:
        return output

    is_valid, message = validate_sql(
        output.sql_query, schema
    )

    if not is_valid:
        return SQLResponse(
            sql_query="",
            explanation=f"Generated SQL rejected: {message}",
            tables_used=[],
            conditions_applied=[]
        )

    tree = sqlglot.parse_one(
        output.sql_query,
        read="sqlite"
    )

    output.tables_used = sorted({
        table.name for table in tree.find_all(exp.Table)
    })

    output.conditions_applied = extract_conditions(
        output.sql_query
    )

    return output
