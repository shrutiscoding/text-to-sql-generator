
import streamlit as st
import json

from sql_generator import generate_sql, validate_sql

st.set_page_config(
    page_title="Text-to-SQL Generator",
    page_icon="🗄️",
    layout="wide"
)

st.title("🗄️ Text-to-SQL Generator")
st.caption("Convert natural language into schema-aware SQL queries.")

st.subheader("Database Schema")

schema_input = st.text_area(
    "Enter database schema (JSON format)",
    value='{"users": ["id", "name", "age", "city"]}',
    height=120
)

st.subheader("Natural Language Question")

question = st.text_input(
    "Enter your question",
    placeholder="Show all users older than 25"
)

if st.button("Generate SQL", type="primary"):

    try:
        schema = json.loads(schema_input)

        if not isinstance(schema, dict):
            st.error("Schema must be a JSON object.")

        elif not question.strip():
            st.warning("Please enter a question.")

        else:
            with st.spinner("Generating SQL using Qwen..."):
                result = generate_sql(schema, question)

            if result.sql_query:

                st.success("SQL generated successfully!")

                st.subheader("Generated SQL")
                st.code(result.sql_query, language="sql")

                st.subheader("Explanation")
                st.write(result.explanation)

                col1, col2 = st.columns(2)

                with col1:
                    st.write("**Tables Used**")
                    st.write(result.tables_used)

                with col2:
                    st.write("**Conditions Applied**")
                    st.write(result.conditions_applied)

                st.subheader("SQL Validation")
                is_valid, message = validate_sql(
                    result.sql_query, schema
                )

                if is_valid:
                    st.success(message)
                else:
                    st.error(message)

                st.download_button(
                    "Download SQL",
                    data=result.sql_query,
                    file_name="generated_query.sql",
                    mime="text/plain"
                )

            else:
                st.warning(result.explanation)

    except json.JSONDecodeError:
        st.error("Invalid JSON schema. Please correct it.")

    except Exception as e:
        st.error(f"Error: {e}")
