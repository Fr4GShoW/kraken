#!/bin/bash
# Quick verification script for Kraken

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

PYTHON="./kraken_env/bin/python3"
[ ! -f "$PYTHON" ] && PYTHON="./.venv/bin/python3"
[ ! -f "$PYTHON" ] && PYTHON="python3"

echo "🔍 Verifying Kraken v8.7 'ContextGuard'"
echo "=================================================="

PASS=0
FAIL=0

# Test imports
test_import() {
    if $PYTHON -c "from $1 import $2" 2>/dev/null; then
        echo "✅ $1.$2"
        ((PASS++))
    else
        echo "❌ $1.$2"
        ((FAIL++))
    fi
}

echo ""
echo "📦 Core Modules:"
test_import "core.visual" "ModernVisualEngine"
test_import "core.persistent_memory" "PersistentMemoryEngine"
test_import "core.awareness_engine" "CommandAwarenessEngine"
test_import "core.agent_prompts" "AgentMode"
test_import "core.command_executor" "EnhancedCommandExecutor"

echo ""
echo "🛣️  API Routes:"
test_import "api.routes.core" "core_bp"
test_import "api.routes.tools_binary" "tools_binary_bp"
test_import "api.memory_routes" "memory_bp"

echo ""
echo "⚙️  Server:"
test_import "kraken_server" "app"

echo ""
echo "=================================================="
echo "Results: $PASS passed, $FAIL failed"

if [ $FAIL -eq 0 ]; then
    echo "✨ All verifications passed!"
    exit 0
else
    echo "⚠️  Some verifications failed"
    exit 1
fi
