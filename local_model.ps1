$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
& .\.local-llm\bin\llama-server.exe -m .\.local-llm\instruct.gguf --host 127.0.0.1 --port 8589 -c 4096 -t 6 -np 1 --alias engbnb-local --no-webui

