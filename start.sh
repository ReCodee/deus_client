#!/bin/bash

# Start deus-client in background with nohup
nohup ./deus-client > monitor.log 2>&1 &

echo "deus-client started in background"
echo "PID: $!"
echo "Logs: monitor.log"
echo ""
echo "To view logs: tail -f monitor.log"
echo "To stop: kill \$(pgrep -f deus-client)"
