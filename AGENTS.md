# PennyTrack — Project Development Guidelines

## Project Overview
PennyTrack is a personal expense-tracking application built primarily with Python and Flet.

## Technology Stack
- Python 3.12
- Flet 1.2.1
- SQLite for local data storage

## Development Rules
1. Use Python and Flet unless explicitly instructed otherwise.
2. Keep the application modular and maintainable.
3. Avoid putting the entire application in one Python file.
4. Use meaningful variable, function, and class names.
5. Keep UI components separate from business logic and database operations.
6. Do not introduce unnecessary dependencies.
7. Do not modify unrelated files.
8. Explain important code changes and dependencies.
9. Report errors, assumptions, and testing results.
10. Prioritize responsive layouts and polished UI design.

## Learning Requirement
The developer is learning the technologies while building the application. Explain new concepts, important functions, and architectural decisions rather than generating unexplained code.

## Code Commenting and Documentation Rules
1. Add meaningful comments throughout the code to explain what each logical section does.
2. Add comments before important functions and classes explaining their purpose.
3. Explain important variables and state management where their purpose is not obvious.
4. Explain event handlers, button-click operations, validation, and data flow.
5. Explain complex logic step by step.
6. Use Python docstrings for important functions and classes.
7. Use section comments to identify different parts of a file.
8. Avoid unnecessary comments that merely repeat the code.
9. Keep comments updated whenever the related code changes.
10. Write comments in simple, beginner-friendly English.


## After Every Implementation
Provide:
1. Files created or modified.
2. Explanation of important code sections.
3. Explanation of functions and event flow.
4. Important dependencies and APIs used.
5. How to run and test the feature.
6. Potential bugs, limitations, or edge cases.
7. A short debugging guide identifying where to investigate if something fails.

## Current Status
- Python environment configured.
- Flet installed.
- First application successfully launched.
- Initial entry point: main.py.