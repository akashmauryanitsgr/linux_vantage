#!/bin/bash
# Run once to enable fan/platform control without password prompts
TEE_PATH=$(which tee)
USER_NAME=$(whoami)
RULE="$USER_NAME ALL=(ALL) NOPASSWD: $TEE_PATH"
SUDOERS_FILE="/etc/sudoers.d/linux-vantage-fan"

echo "Writing: $RULE"
echo "$RULE" | sudo tee "$SUDOERS_FILE"
sudo chmod 440 "$SUDOERS_FILE"
sudo visudo -c -f "$SUDOERS_FILE" && echo "OK!" || echo "Syntax error!"
