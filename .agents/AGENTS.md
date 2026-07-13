# Project-Specific AI Rules for 2nd.brain

- **MANDATORY CONTEXT READING**: At the very beginning of any task or new conversation in this project, you MUST use the `view_file` tool to read the contents of `d:\2nd.brain\windows_context.md`. This file contains the "Context Window" — a highly distilled summary of the project's current architecture, ongoing refactors (v2.0), and crucial code rules (like circular import avoidance).
- **Task Delegation**: If the user asks you to take on a task from the board, check `d:\2nd.brain\working.md` to see the exact requirements of the task.
- **Code Philosophy**: Follow the YAGNI (You Aren't Gonna Need It) principle. Write the simplest possible code to achieve the goal. Do not over-engineer.
- **Database Connectivity**: Never import `get_db_connection` from `app.db.sqlite`. Always import it from `app.db.connection` to prevent circular imports.
