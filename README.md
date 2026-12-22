# Text-to-SQL Generator

An AI-powered application that converts natural language questions into SQL queries using a schema-aware Small Language Model (SLM).

The project uses Qwen3-0.6B, LangChain, vLLM, and SQLGlot to generate, validate, and explain SQL queries based on a user-provided database schema.

## Features

- Convert natural language questions into SQL queries.
- Generate schema-aware SQL without inventing tables or columns.
- Detect ambiguous user requests.
- Identify unsupported columns.
- Reject requests with missing database schemas.
- Detect requests for tables that do not exist in the provided schema.
- Generate structured JSON responses.
- Validate SQL queries using SQLGlot.
- Extract tables and conditions from generated SQL.
- Display generated SQL and explanations using Streamlit.
- Download generated SQL queries.
- Restrict generated queries to SELECT statements.

## Application Screenshots

### Main Application Interface

![Text-to-SQL Generator Main UI](screenshots/main-ui.PNG)

### SQL Generation

![SQL Generation](screenshots/sql-generation.PNG)

### SQL Validation

![SQL Validation](screenshots/sql-validation.PNG)

### Unknown Table Detection

![Unknown Table Detection](screenshots/guardrail-error.PNG)

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| Qwen3-0.6B | Language model for SQL generation |
| vLLM | Model serving and inference |
| LangChain | LLM integration and prompt management |
| Streamlit | Web application interface |
| Pydantic | Structured output validation |
| SQLGlot | SQL parsing and validation |
| SQLite | SQL execution testing |
| Pytest | Testing framework |
| Google Colab | GPU-based model experimentation |

## Project Architecture

The application follows these steps:

1. **User Input:** User provides a database schema and natural language question.
2. **Input Guardrails:** Checks for missing schemas, ambiguous terms, unsupported columns, and unknown requested tables.
3. **Prompt Engineering:** LangChain prepares the schema and question for the language model.
4. **SQL Generation:** Qwen3-0.6B generates a structured response.
5. **Output Parsing:** JSON parsing and Pydantic validate the response structure.
6. **SQL Validation:** SQLGlot checks SQL syntax, tables, columns, aliases, and query type.
7. **Metadata Extraction:** Tables used and conditions applied are extracted from the validated SQL.
8. **User Interface:** Streamlit displays the generated SQL, explanation, and validation status.

## Project Structure

```text
text-to-sql-generator/
│
├── app.py
├── sql_generator.py
├── requirements.txt
├── README.md
├── .gitignore
├── evaluation_dataset.json
├── evaluation_results.json
├── evaluation_summary.json
│
├── screenshots/
│   ├── main-ui.png
│   ├── sql-generation.png
│   ├── sql-validation.png
│   └── guardrail-error.png
│
└── notebook/
    └── text_to_sql_slm_experiments.ipynb
```

## Installation

### 1. Clone the Repository

```bash
git clone https://github.com/shrutiscoding/text-to-sql-generator.git
cd text-to-sql-generator
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

## Model Setup

The project uses Qwen3-0.6B served through vLLM.

### Install vLLM

```bash
pip install vllm
```

### Start the Model Server

```bash
vllm serve Qwen/Qwen3-0.6B \
    --dtype half \
    --max-model-len 2048 \
    --port 8000
```

The application connects to the OpenAI-compatible endpoint:

```text
http://localhost:8000/v1
```

**Note:** Model serving requires a compatible GPU environment and sufficient memory. Google Colab with a supported GPU can be used for experimentation.

## Run the Application

After starting the model server, open another terminal and execute:

```bash
streamlit run app.py
```

The application will be available at:

```text
http://localhost:8501
```

## Example

### Input Database Schema

```json
{
  "users": ["id", "name", "age", "city"]
}
```

### Natural Language Question

```text
Show all users older than 25
```

### Generated SQL

```sql
SELECT * FROM users WHERE age > 25;
```

### Expected Structured Output

```json
{
  "sql_query": "SELECT * FROM users WHERE age > 25",
  "explanation": "Filter users by their age greater than 25 using the WHERE clause.",
  "tables_used": ["users"],
  "conditions_applied": ["age > 25"]
}
```

## Guardrails and Validation

The project implements input guardrails and SQL validation checks.

### Input Guardrails

- Rejects requests when the schema is missing.
- Detects ambiguous terms such as recent and latest.
- Identifies potentially unsupported columns.
- Detects requests for tables that do not exist in the provided schema.
- Prevents SQL generation when input requirements are not satisfied.

### SQL Validation

SQLGlot is used to:

- Parse SQL queries.
- Allow only SELECT statements.
- Reject unknown tables.
- Reject unknown columns.
- Detect invalid table aliases.
- Detect ambiguous unqualified columns.
- Reject multiple SQL statements.

## Evaluation Results

The project was evaluated using a dataset of 20 test cases covering:

- Simple filtering
- Aggregation
- Sorting
- Multiple conditions
- Unsupported columns
- Missing database schema
- Ambiguous requests
- Missing date columns
- Range filtering

### Evaluation Summary

| Metric | Result |
|---|---:|
| Total test cases | 20 |
| Passed | 20 |
| Failed | 0 |
| Pass rate | 100% |

All 20 test cases passed the expected outcome checks and SQL validation checks.

### Evaluation Artifacts

- `evaluation_dataset.json`
- `evaluation_results.json`
- `evaluation_summary.json`

### Additional Controlled Tests

- SQLite execution: 14/14 passed.
- Manual semantic comparison: 14/14 passed.
- Streamlit interface tests: 4/4 passed.

These results represent controlled tests on small datasets and do not indicate general-purpose accuracy.

## Limitations

- Supports SELECT queries only.
- Requires users to provide an explicit database schema.
- Ambiguous requests require clarification.
- SQL validation does not cover every advanced SQL construct.
- Generated SQL quality depends on the language model.
- The current application generates and validates SQL; it does not connect to arbitrary user databases for live execution.

## Future Enhancements

- Support additional database dialects.
- Improve semantic understanding of natural language questions.
- Add more comprehensive SQL validation.
- Integrate live database connections.
- Expand the evaluation dataset.
- Add query execution and result visualization.
- Improve the user interface and error handling.

## Author

**Shruti Chougale**

GitHub: https://github.com/shrutiscoding
