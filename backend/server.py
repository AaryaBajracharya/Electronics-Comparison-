
import os
import uvicorn
from backend.src.app import app 


if __name__ == "__main__":
    uvicorn.run(
        "backend.src.app:app",
        host="0.0.0.0",
        port=8000,
        
    )
