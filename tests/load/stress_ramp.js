import http from 'k6/http';
import { check } from 'k6';

export let options = {
  stages: [
    { duration: '30s', target: 50 },   // ramp to 50 VU
    { duration: '1m', target: 200 },   // ramp to 200 VU
    { duration: '30s', target: 500 },  // spike to 500 VU
    { duration: '30s', target: 100 },  // cool down
  ],
  thresholds: {
    http_req_duration: ['p(95)<1000'],
  },
};

const BASE_URL = 'http://localhost:8080';

export default function () {
  // Test /metrics endpoint (known working)
  const res = http.get(`${BASE_URL}/metrics`);
  check(res, {
    'metrics status': (r) => r.status === 200,
  });

  // Also test API v1 (even if 404, we measure latency)
  http.get(`${BASE_URL}/api/v1/health`);
  http.get(`${BASE_URL}/api/v1/stats`);
}
