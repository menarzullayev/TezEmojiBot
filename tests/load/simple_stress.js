import http from 'k6/http';
import { check, group, sleep } from 'k6';

export let options = {
  vus: 10,
  duration: '1m',
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<1000'],
    http_req_failed: ['rate<0.05'],
  },
};

const BASE_URL = 'http://localhost:8080';

export default function () {
  group('API Health', () => {
    const res = http.get(`${BASE_URL}/api/v1/health`);
    check(res, {
      'status 200': (r) => r.status === 200,
    });
  });

  group('API Stats', () => {
    const res = http.get(`${BASE_URL}/api/v1/stats`);
    check(res, {
      'status 200': (r) => r.status === 200,
    });
  });

  sleep(1);
}
