#!/bin/bash
# simple load and stress test with ApacheBench (ab), it comes with macOS
# the backend has to be running first (docker compose up)
#
# how to run: ./tests/load/load_test.sh
# or another address and file: ./tests/load/load_test.sh http://127.0.0.1:8000 my_results.txt

BASE_URL=${1:-http://127.0.0.1:8000}
RESULT_FILE=${2:-docs/LOAD_TEST_RESULTS.txt}

# only the pages that need no login. /chat is left out because it calls the AI model
PAGES="/health /ready /events /courses /professors"

# how many users at the same time. 1 is normal, 100 is the stress part
USERS="1 10 50 100"
REQUESTS=500

if ! command -v ab > /dev/null; then
  echo "ab is not installed"
  exit 1
fi

echo "Load test on $(date)" > "$RESULT_FILE"
echo "address: $BASE_URL, $REQUESTS requests for every row" >> "$RESULT_FILE"
echo "this was run on one laptop with docker, not on a real server" >> "$RESULT_FILE"
echo "" >> "$RESULT_FILE"
printf "%-13s %5s %9s %8s %8s %8s %7s\n" "page" "users" "req/sec" "avg ms" "p95 ms" "max ms" "errors" | tee -a "$RESULT_FILE"

for page in $PAGES; do
  for users in $USERS; do
    result=$(ab -n $REQUESTS -c "$users" -q "$BASE_URL$page" 2>&1)

    rps=$(echo "$result" | grep "Requests per second" | awk '{print $4}')
    avg=$(echo "$result" | grep "Time per request" | head -1 | awk '{print $4}')
    p95=$(echo "$result" | grep "  95%" | awk '{print $2}')
    max=$(echo "$result" | grep " 100%" | awk '{print $2}')
    failed=$(echo "$result" | grep "Failed requests" | awk '{print $3}')
    bad=$(echo "$result" | grep "Non-2xx responses" | awk '{print $3}')

    # no numbers at all means ab could not connect
    if [ -z "$rps" ]; then
      echo "ab could not test $BASE_URL$page, is the backend running?" | tee -a "$RESULT_FILE"
      exit 1
    fi

    # errors = failed requests + answers that were not 200
    errors=$((failed + ${bad:-0}))
    printf "%-13s %5s %9s %8s %8s %8s %7s\n" "$page" "$users" "$rps" "$avg" "$p95" "$max" "$errors" | tee -a "$RESULT_FILE"
  done
done

echo "" >> "$RESULT_FILE"
echo "saved in $RESULT_FILE"
