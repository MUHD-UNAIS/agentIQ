# Agent IQ

### Generative Adaptive Benchmarking Framework for AI Agents

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi)
![React](https://img.shields.io/badge/React-Frontend-61DAFB?logo=react)
![Docker](https://img.shields.io/badge/Docker-Isolated%20Execution-2496ED?logo=docker&logoColor=white)
![Status](https://img.shields.io/badge/Status-In%20Development-orange)

## Overview

**Agent IQ** is a research-oriented, agent-agnostic benchmarking framework designed to evaluate the capabilities of AI agents through dynamically generated tasks, automated grading and adaptive assessment.

Unlike conventional benchmarks that administer fixed problem sets and primarily report aggregate scores, Agent IQ aims to analyze previous evaluation results, identify weaknesses and generate new tasks tailored to an agent's estimated capabilities and uncertainty.

The framework combines **Item Response Theory (IRT)** and **Computerized Adaptive Testing (CAT)** with execution-based grading to produce multidimensional capability profiles.

## Project Objectives

- Evaluate different AI agents through standardized API and CLI adapters.
- Generate new benchmark tasks dynamically based on previous performance.
- Independently validate generated tasks before administering them.
- Evaluate coding solutions through isolated execution and automated tests.
- Estimate individual capabilities using IRT and guide subsequent tasks using CAT.
- Compare adaptive evaluation with conventional static benchmarking under controlled conditions.
- Extend the framework to mathematical and logical reasoning after completing coding benchmarking.

## Evaluation Domains

| Domain | Capability | Development scope |
| --- | --- | --- |
| Coding | Bug Localization | First release |
| Coding | Patch Correctness | First release |
| Coding | Multi-File Coordination | First release |
| Coding | Test-Suite Reasoning | First release |
| Mathematics | Mathematical Reasoning | Later extension |
| Logic | Logical Reasoning | Later extension |

## Proposed System Architecture

```mermaid
flowchart TD
    U[User] --> UI[React Dashboard]
    UI --> API[FastAPI Backend]
    API --> E[Benchmarking Engine]
    E --> D[Adaptive Decision Engine - CAT]
    B[Task Bank] --> D
    D --> G[Dynamic Task Generator]
    D --> V[Task Validator]
    G --> V
    V -->|Invalid task - bounded retry| G
    V -->|Valid task| A[Universal Agent Adapter]
    A --> AI[Candidate AI Agent]
    AI --> GR[Isolated Execution and Grading]
    GR --> H[Evaluation History]
    H --> I[IRT Capability Estimator]
    H --> F[Failure Analysis]
    F --> D
    I -->|Continue evaluation| D
    I -->|Stopping condition reached| R[Benchmark Report]
    R --> UI
```

## Dynamic Benchmarking Workflow

1. Initialize the agent's capability profile and evaluation budget.
2. Select an initial task from the verified task bank.
3. Dispatch public task information through the agent adapter.
4. Collect the response or code patch and evaluate it using hidden tests.
5. Analyze the result and update the relevant capability estimate.
6. Determine the next target capability and difficulty using CAT.
7. Generate a new targeted task using controlled code mutation, procedural generation or optional LLM assistance.
8. Validate the generated task independently and repeat until the stopping condition is reached.
9. Produce a capability profile, evaluation history and benchmark report.

Generated tasks must be reproducible and validated. Statistical difficulty estimates remain provisional until calibrated. Infrastructure errors are recorded separately from incorrect solutions.

## Core Modules

| Module | Responsibility |
| --- | --- |
| Universal Agent Adapter | Standardized communication with supported AI agents |
| Task Repository | Seed tasks, repository metadata and verified generated tasks |
| Dynamic Task Generator | Create targeted benchmark tasks from evaluation history |
| Task Validator | Check task validity, reference solutions and test effectiveness |
| Execution Harness | Prepare isolated workspaces and collect agent outputs |
| Grading Engine | Execute hidden and regression tests and record results |
| Failure Analysis | Identify potential weaknesses from diagnostic evidence |
| IRT Estimator | Estimate capability and uncertainty |
| CAT Selector | Select the next capability and target difficulty |
| Reporting Engine | Generate capability profiles and comparison reports |

## Technology Stack

| Component | Technology |
| --- | --- |
| Frontend | React, Vite, Tailwind CSS (planned) |
| Frontend tooling | Node.js, npm |
| Backend | Python, FastAPI |
| Benchmarking engine | Python |
| AI integration | LiteLLM, HTTPX, custom API/CLI adapters |
| Statistical modelling | NumPy, SciPy |
| Coding task generation | Python AST, controlled mutation, Hypothesis |
| Automated grading | Pytest, Docker SDK |
| Database | PostgreSQL, SQLAlchemy (planned) |
| Visualization | Recharts (planned) |
| Mathematical extension | SymPy |
| Logical extension | Z3 Solver |
| Version control | Git, GitHub |

Node.js is intended for frontend development and builds; the backend and core engine use Python rather than Express.js.

## Proposed Project Structure

```text
Agent-IQ/
├── frontend/                 # React application
├── backend/                  # FastAPI and database integration
├── agents/                   # API and CLI adapters
├── engine/                   # Benchmark orchestration, IRT and CAT
├── generators/               # Dynamic task generation
├── validators/               # Generated task verification
├── graders/                  # Automated grading
├── sandbox/                  # Isolated execution
├── datasets/                 # Seed tasks and metadata
├── results/                  # Local evaluation outputs
├── tests/                    # Automated framework tests
├── main.py                   # CLI entry point (planned)
├── requirements.txt          # Python dependencies (planned)
├── .env.example              # Configuration template (planned)
├── .gitignore
└── README.md
```

The structure is a proposed layout and may evolve during implementation.

## System Requirements

| Component | Minimum development setup | Recommended |
| --- | --- | --- |
| CPU | 4 cores | 6–8 cores or more |
| RAM | 8 GB | 16 GB or more |
| Free SSD space | 50 GB | 150 GB or more |
| GPU | Not required for external AI APIs | Optional for local models |
| OS | Windows 11 with WSL2 or Linux | Linux or WSL2 |
| Internet | Required for external AI APIs | Stable broadband |

These are estimated development requirements. Large repositories and parallel execution may require more resources.

## Getting Started

### Prerequisites

Install Python 3.12, Git, Docker, and Node.js (for the frontend). On Windows, configure WSL2 and Docker Desktop before running container-based tasks.

### Set Up the Python Environment

Run these commands from the cloned repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

On Linux or WSL2:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

Install the initial engine dependencies:

```bash
python -m pip install numpy scipy docker pytest hypothesis litellm httpx pydantic python-dotenv
```

Once the project dependency file is available, use `python -m pip install -r requirements.txt` instead.

### Verify Docker

```bash
docker --version
docker run --rm hello-world
```

### Configure AI Access

Use the credentials required by your chosen provider or CLI agent. Store secrets in a local `.env` file or a secure environment variable, never in source code. For example, for an OpenAI API adapter:

```dotenv
OPENAI_API_KEY=your_api_key_here
```

Ensure `.env` is excluded from Git. The exact configuration contract will be documented as adapters are implemented.

### Running Agent IQ

The intended CLI entry point is `python main.py`. It will become available once the initial engine is implemented. If a Vite frontend has already been scaffolded, run `npm install` and `npm run dev` from its directory to start the frontend development server.

## Development Roadmap

- [ ] Phase 1: Environment setup and common task/result contracts
- [ ] Phase 2: Static coding evaluation with the first AI adapter
- [ ] Phase 3: Isolated execution and automated grading
- [ ] Phase 4: Dynamic coding task generation and validation
- [ ] Phase 5: IRT, CAT and failure-driven adaptive evaluation
- [ ] Phase 6: Multi-agent and repository-level benchmarking
- [ ] Phase 7: Experimental validation of coding benchmarks
- [ ] Phase 8: Backend, database and frontend integration
- [ ] Phase 9: Mathematical reasoning benchmarking
- [ ] Phase 10: Logical reasoning benchmarking
- [ ] Phase 11: Final integration and documentation

## Benchmark Results

Planned reports will include per-capability ability estimates, uncertainty intervals, task difficulty, pass/fail outcomes, execution time, token usage and cost where available. Raw pass rates will be reported separately from calibrated capability scores; raw rates from different adaptive task sets should not be treated as directly comparable.

## Security and Evaluation Integrity

Agent-generated code is untrusted. The execution harness must enforce resource limits, timeouts, restricted network and filesystem access, and non-root execution. Hidden tests and credentials must remain inaccessible to the candidate agent. Generated tasks must be independently verified, and benchmark comparisons should control tool access, model configuration and execution budgets. Docker alone is not a complete security boundary.

## Research References

- [HumanEval](https://github.com/openai/human-eval) — function-level coding evaluation.
- [MBPP](https://arxiv.org/abs/2108.07732) — basic programming problems.
- [SWE-bench](https://github.com/SWE-bench/SWE-bench) — repository-level software engineering evaluation.
- Lord, F. M. (1980). *Applications of Item Response Theory to Practical Testing Problems*.
- Wainer, H. (2000). *Computerized Adaptive Testing: A Primer*.

## Project Team

| Member |
| --- |
| Abhishek Raj |
| Muhammed Aman PP |
| Muhammed Unais P |
| Shamil Niswan TKC |
| Mubashira KP |

**Institution:** Cochin University College of Engineering Kuttanad (CUCEK)  
**University:** Cochin University of Science and Technology (CUSAT)  
**Department:** Information Technology  
**Project:** B.Tech Major Project, 2026–2027

## Project Status

Agent IQ is under development. The architecture, roadmap and features described here are design targets; implementation status and experimental results will be updated as development progresses.

## License

A project license has not yet been specified. The team should agree on a license before distributing the software for reuse.
