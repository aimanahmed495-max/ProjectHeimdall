// k6 load test for the Heimdall API.
//
// Usage: see scripts/k6/README.md. Credentials come from the environment and
// are never printed. All requests are reads against existing endpoints.
import http from "k6/http";
import { check, fail, sleep } from "k6";

const BASE_URL = (__ENV.BASE_URL || "http://localhost:8000").replace(/\/+$/, "");
const USERNAME = __ENV.K6_USERNAME;
const PASSWORD = __ENV.K6_PASSWORD;

// Stage sizes can be shortened for a smoke run: K6_STAGE_SCALE=0.2
const SCALE = Number(__ENV.K6_STAGE_SCALE || 1);
const secs = (n) => `${Math.max(1, Math.round(n * SCALE))}s`;

export const options = {
  scenarios: {
    // Ramp: realistic load, grows to 20 virtual users, holds, then drains.
    ramp: {
      executor: "ramping-vus",
      exec: "browse",
      startVUs: 0,
      stages: [
        { duration: secs(20), target: 20 },
        { duration: secs(40), target: 20 },
        { duration: secs(10), target: 0 },
      ],
      gracefulRampDown: "5s",
    },
    // Stress: starts after the ramp, pushes to 100 virtual users.
    stress: {
      executor: "ramping-vus",
      exec: "browse",
      startTime: secs(80),
      startVUs: 0,
      stages: [
        { duration: secs(20), target: 100 },
        { duration: secs(30), target: 100 },
        { duration: secs(10), target: 0 },
      ],
      gracefulRampDown: "5s",
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<500"],
    http_req_failed: ["rate<0.01"],
  },
};

const PUBLIC_PATHS = ["/health", "/ready"];
const AUTH_PATHS = ["/sources", "/threat-events", "/camera-states"];

/** Log in once; the token is shared with every virtual user. */
export function setup() {
  if (!USERNAME || !PASSWORD) {
    fail("Set K6_USERNAME and K6_PASSWORD (see scripts/k6/README.md).");
  }
  const res = http.post(
    `${BASE_URL}/auth/login`,
    JSON.stringify({ username: USERNAME, password: PASSWORD }),
    { headers: { "Content-Type": "application/json" } }
  );
  if (res.status !== 200) {
    // Status only. Never print the body, the URL credentials or the token.
    fail(`login failed with HTTP ${res.status}`);
  }
  return { token: res.json("access_token") };
}

/** One iteration: every endpoint once, with a short think time. */
export function browse(data) {
  for (const path of PUBLIC_PATHS) {
    const res = http.get(`${BASE_URL}${path}`, { tags: { endpoint: path } });
    check(res, { [`${path} 200`]: (r) => r.status === 200 });
  }
  const headers = { Authorization: `Bearer ${data.token}` };
  for (const path of AUTH_PATHS) {
    const res = http.get(`${BASE_URL}${path}`, { headers, tags: { endpoint: path } });
    check(res, { [`${path} 200`]: (r) => r.status === 200 });
  }
  sleep(1);
}
