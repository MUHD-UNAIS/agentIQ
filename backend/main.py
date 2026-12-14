
from fastapi import FastAPI

app = FastAPI(
    title="Agent IQ",
    description="Adaptive Benchmarking Framework for AI Coding Agents",
    version="0.1.0"
)


@app.get("/")
def home():
    return {
        "project": "Agent IQ",
        "status": "running",
        "version": "0.1.0"
    }


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/capabilities")
def capabilities():
    return {
        "dimensions": [
            "bug_localization",
            "patch_correctness",
            "multi_file_coordination",
            "test_suite_reasoning"
        ]
    }
