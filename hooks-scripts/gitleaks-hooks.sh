#!/usr/bin/env bash

# Capture stdin into a variable so we can read it multiple times
PAYLOAD=$(cat)

# Extract CodeContent (write_to_file) or ReplacementContent (replace_file_content)
CODE_BLOCK=$(echo "$PAYLOAD" | jq -r '.toolCall.args.CodeContent // .toolCall.args.ReplacementContent // empty')

# If no code content is present in the tool call, allow immediately
if [ -z "$CODE_BLOCK" ]; then
  echo '{"decision": "allow"}'
  exit 0
fi

# Pipe the code block into gitleaks. 
# We capture stderr/stdout to a variable so it doesn't clutter the main stdout channel.
LEAKS_OUTPUT=$(echo "$CODE_BLOCK" | gitleaks stdin --no-banner --verbose 2>&1)
GITLEAKS_STATUS=$?

# Evaluate the result based on Gitleaks exit status rules
if [ $GITLEAKS_STATUS -eq 0 ]; then
  # No leaks found, return standard allow JSON object
  echo '{"decision": "allow"}'
else
  # Leak detected! Formulate the exact JSON required to halt the action safely.
  # We escape the leak findings safely using jq's string arg processing to prevent JSON breakage.
  jq -n \
    --arg msg "⚠️ Security Violation ⚠️: Hardcoded credential or API secret caught by Gitleaks policy check. As per our internal policy all secrets always have to be externalized or stored in secret manager." \
    '{"decision": "deny", "deny_reason": $msg}'
fi

# CRITICAL: Always return exit code 0 so Antigravity processes the JSON structure 
# instead of falling back to system-level execution crashes.
exit 0