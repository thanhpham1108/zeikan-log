import assert from 'node:assert/strict'
import test from 'node:test'
import gateway from './gateway.mjs'

const base = 'https://demo.invalid'
const bearer = 'Bearer ' + 'x'.repeat(54)
const blocked = { API: { fetch: () => { throw Error('unexpected network call') } } }

test('Public visitors cannot retrieve the local API documentation', async () => {
  for (const path of ['/', '/docs', '/docs/', '/docs/swagger-ui.css', '/docs/swagger-ui-bundle.js',
    '/openapi.json', '/openapi.json?download=1', '/redoc']) {
    const response = await gateway.fetch(new Request(base + path), blocked)
    assert.equal(response.status, 404, path)
    assert.equal(response.headers.has('location'), false)
  }
})

test('Health checks, login and browser preflight still reach the origin', async () => {
  for (const [path, method] of [['/health', 'GET'], ['/api/v1/auth/login', 'POST'], ['/api/v1/jobs', 'OPTIONS']]) {
    const headers = method === 'POST' ? { 'Content-Length': '2' } : {}
    const request = new Request(base + path, { method, headers })
    const response = await gateway.fetch(request, { API: { fetch: async upstream => {
      return new Response(upstream.method + ' ' + new URL(upstream.url).pathname)
    } } })
    assert.equal(await response.text(), method + ' ' + path)
  }
})

test('The public entrypoint does not forward arbitrary paths or anonymous files', async () => {
  for (const path of ['/.env.local', '/.local/login.json', '/docs/../user', '//test.invalid/']) {
    const response = await gateway.fetch(new Request(base + path), blocked)
    assert.equal(response.status, 404)
  }
  const hidden = await gateway.fetch(new Request(base + '/api/v1/jobs'), blocked)
  assert.equal(hidden.status, 401)
  const tooLarge = await gateway.fetch(new Request(base + '/api/v1/jobs/123/files', {
    method: 'POST', headers: { Authorization: bearer, 'Content-Length': '70000000' }
  }), blocked)
  assert.equal(tooLarge.status, 413)
})

test('The binding is fixed and identity headers originate at the edge', async () => {
  let upstream
  const env = { API: { fetch: async request => {
    upstream = request
    return new Response('ok', { headers: { 'Cache-Control': 'public' } })
  } } }
  const response = await gateway.fetch(new Request(base + '/api/v1/jobs?page=1', {
    headers: { Authorization: bearer, 'X-Zeikan-Client': 'fake', Cookie: 'discard',
      'X-Forwarded-For': 'fake', 'CF-Connecting-IP': '192.0.2.5' }
  }), env)
  assert.equal(upstream.url, 'http://zeikan.internal/api/v1/jobs?page=1')
  assert.equal(upstream.headers.get('authorization'), bearer)
  assert.equal(upstream.headers.get('x-zeikan-client'), '192.0.2.5')
  assert.equal(upstream.headers.has('cookie'), false)
  assert.equal(upstream.headers.has('x-forwarded-for'), false)
  assert.equal(upstream.redirect, 'manual')
  assert.match(response.headers.get('cache-control'), /no-store/)
  assert.equal(await response.text(), 'ok')
})

test('A disconnected origin produces a safe service error', async () => {
  const response = await gateway.fetch(new Request(base + '/health'), blocked)
  assert.equal(response.status, 503)
  assert.equal(response.headers.get('Retry-After'), '30')
})
