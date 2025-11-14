#!/bin/bash
echo "========================================"
echo "MYNTRA UPLOAD PROGRESS - LOCAL WEAVIATE"
echo "========================================"
echo ""
echo "📊 Current Status:"
curl -s http://localhost:8000/stats | python3 -c "import sys, json; d=json.load(sys.stdin); print(f'   Images in Weaviate: {d[\"total_images\"]:,}')"
echo ""
echo "💾 Storage Usage:"
echo "   Total: $(df -h /disk102 | tail -1 | awk '{print $2}')"
echo "   Used: $(df -h /disk102 | tail -1 | awk '{print $3}')"
echo "   Available: $(df -h /disk102 | tail -1 | awk '{print $4}')"
echo "   Weaviate data: $(sudo du -sh /disk102/weaviate_data 2>/dev/null | awk '{print $1}')"
echo ""
echo "📈 Upload Progress:"
python3 -c "import json; d=json.load(open('/disk106/ronakbhatt/vectordb-weaviate/upload_progress.json')); print(f'   Files tracked: {len(d):,}')" 2>/dev/null
echo ""
echo "⚙️  Processes:"
if ps aux | grep -q "[u]pload_images_async"; then
    echo "   ✅ Upload: RUNNING"
else
    echo "   ❌ Upload: STOPPED"
fi
if ps aux | grep -q "python.*main.py"; then
    echo "   ✅ API Server: RUNNING on port 8000"
else
    echo "   ❌ API Server: STOPPED"
fi
echo ""
echo "📝 Recent Logs:"
tail -5 /disk106/ronakbhatt/vectordb-weaviate/upload_local_resume.log 2>/dev/null || echo "   No logs yet"
echo ""
echo "========================================"
