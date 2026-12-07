#!/bin/bash
# Kraken AI - Redis Setup Helper

echo "Redis Setup Options:"
echo "===================="
echo ""
echo "1. Disable Redis password (recommended for local development):"
echo "   sudo sed -i 's/^requirepass/#requirepass/' /etc/redis/redis.conf"
echo "   sudo systemctl restart redis"
echo ""
echo "2. If Redis is not installed:"
echo "   sudo apt update && sudo apt install -y redis-server"
echo "   sudo systemctl enable redis-server"
echo "   sudo systemctl start redis-server"
echo ""
echo "3. Test Redis connection:"
echo "   redis-cli ping"
echo ""
