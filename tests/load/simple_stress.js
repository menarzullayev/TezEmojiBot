import http from 'k6/http';
import { check, group, sleep } from 'k6';

export let options = {
  vus: 1,
  duration: '30s',
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    http_req_failed: ['rate<0.05'],
  },
};

// Use env variable BASE_URL if set, otherwise fallback to localhost
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';

export default function () {
  group('API Ping', () => {
    const res = http.get(`${BASE_URL}/ping`);
    check(res, {
      'status 200': (r) => r.status === 200,
    });
  });

  sleep(1);
}
