import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:5000';

export const options = {
  vus: 20,
  duration: '20s',
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<200'],
  },
};

export function setup() {
  const loginRes = http.post(
    `${BASE_URL}/api/auth/login`,
    JSON.stringify({ email: 'nguyenvanan@example.com', password: '123456' }),
    { headers: { 'Content-Type': 'application/json' } },
  );
  check(loginRes, { 'setup login 200': (r) => r.status === 200 });
  return { token: loginRes.json().token };
}

export default function (data) {
  const params = { headers: { Authorization: `Bearer ${data.token}` } };
  const batch = http.batch([
    ['GET', `${BASE_URL}/api/health`],
    ['GET', `${BASE_URL}/api/games`],
    ['GET', `${BASE_URL}/api/games?q=action&sort=price_desc`, null, params],
    ['GET', `${BASE_URL}/api/games/1/reviews`],
    ['GET', `${BASE_URL}/api/library`, null, params],
    ['GET', `${BASE_URL}/api/wishlist`, null, params],
    ['GET', `${BASE_URL}/api/users/me/stats`, null, params],
    ['GET', `${BASE_URL}/api/coupons`],
  ]);
  for (const res of batch) {
    check(res, { 'status 200': (r) => r.status === 200 });
  }
  sleep(0.1);
}
