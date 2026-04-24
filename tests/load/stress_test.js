import http from 'k6/http';
import { check, group, sleep } from 'k6';
import { Rate, Counter, Trend } from 'k6/metrics';

// Custom metrics
const errorRate = new Rate('errors');
const requestCount = new Counter('requests');
const requestDuration = new Trend('request_duration');
const successRate = new Rate('success');

// Configuration
const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const TELEGRAM_USER_ID = __ENV.USER_ID || '123456789';

export const options = {
  scenarios: {
    baseline: {
      executor: 'rampingVUs',
      startVUs: 0,
      stages: [
        { duration: '1m', target: 10 },   // ramp to 10 VU over 1min
      ],
      gracefulStop: '10s',
    },
    rampup: {
      executor: 'rampingVUs',
      startVUs: 0,
      stages: [
        { duration: '30s', target: 50 },
        { duration: '1m', target: 200 },
        { duration: '1m', target: 500 },
        { duration: '30s', target: 0 },
      ],
      gracefulStop: '10s',
    },
    spike: {
      executor: 'rampingVUs',
      startVUs: 100,
      stages: [
        { duration: '30s', target: 100 },
        { duration: '10s', target: 1000 },  // spike
        { duration: '30s', target: 100 },
      ],
      gracefulStop: '10s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<1000'],  // 95% <500ms, 99% <1s
    errors: ['rate<0.05'],                            // <5% error rate
  },
};

export default function () {
  group('Health & Stats', () => {
    healthCheck();
    statsCheck();
  });

  group('User Operations', () => {
    userStats();
  });

  sleep(1);
}

function healthCheck() {
  const res = http.get(`${BASE_URL}/api/v1/health`);
  const success = check(res, {
    'health status is 200': (r) => r.status === 200,
    'health response has "ok"': (r) => r.body.includes('ok'),
  });

  requestCount.add(1);
  requestDuration.add(res.timings.duration);
  successRate.add(success);
  if (!success) errorRate.add(1);
}

function statsCheck() {
  const res = http.get(`${BASE_URL}/api/v1/stats`);
  const success = check(res, {
    'stats status is 200': (r) => r.status === 200,
    'stats response has users': (r) => {
      try {
        return JSON.parse(r.body).total_users > 0;
      } catch (e) {
        return false;
      }
    },
  });

  requestCount.add(1);
  requestDuration.add(res.timings.duration);
  successRate.add(success);
  if (!success) errorRate.add(1);
}

function userStats() {
  const res = http.get(`${BASE_URL}/api/v1/users/${TELEGRAM_USER_ID}`);
  const success = check(res, {
    'user API status is 200 or 404': (r) => r.status === 200 || r.status === 404,
  });

  requestCount.add(1);
  requestDuration.add(res.timings.duration);
  successRate.add(success);
  if (!success) errorRate.add(1);
}
