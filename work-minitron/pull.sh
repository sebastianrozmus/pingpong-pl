#!/bin/bash
# Jednorazowe pobranie GGUF Minitrona do E:\ollama-minitron\models (bez ładowania modelu do RAM/VRAM).
source /mnt/d/dev/pingpong-pl/work-minitron/ollama_minitron.sh
start_mini_server || exit 1
curl -s -N $MINI_URL/api/pull -d '{"model":"hf.co/speakleash/Bielik-Minitron-7B-v3.0-Instruct-GGUF:Q5_K_M"}' | tail -2
curl -s $MINI_URL/api/show -d '{"model":"hf.co/speakleash/Bielik-Minitron-7B-v3.0-Instruct-GGUF:Q5_K_M"}' > /mnt/d/dev/pingpong-pl/work-minitron/logs/show.json
stop_mini_server
