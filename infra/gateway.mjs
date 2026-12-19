// One private VPC Service binding, fixed origin, no generic proxy or file access.
const publicPaths = new Set([
  '/health', '/docs', '/docs/swagger-ui.css', '/docs/swagger-ui-bundle.js', '/openapi.json'
])
const maxBytes = 64 * 1024 * 1024

function reply(status, detail, headers = {}) {
  return Response.json({ detail }, {
    status, headers: { 'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff', ...headers }
  })
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url)
    if (url.protocol !== 'https:') {
      if (request.method !== 'GET') return reply(400, 'Cần HTTPS.')
      url.protocol = 'https:'
      return Response.redirect(url.toString(), 308)
    }
    if (url.pathname === '/') return Response.redirect(url.origin + '/docs', 302)
    const api = url.pathname.startsWith('/api/v1/')
    if (!api && !publicPaths.has(url.pathname)) return reply(404, 'Không tìm thấy.')
    if (!['GET', 'POST', 'PATCH', 'OPTIONS'].includes(request.method)) return reply(405, 'Sai phương thức.')
    if (api && request.method !== 'OPTIONS' && url.pathname !== '/api/v1/auth/login' &&
      !/^Bearer [A-Za-z0-9_-]{54}$/i.test(request.headers.get('Authorization') || '')) {
      return reply(401, 'Cần đăng nhập.', { 'WWW-Authenticate': 'Bearer' })
    }
    if (request.method === 'PATCH' || request.method === 'POST') {
      const length = request.headers.get('content-length')
      if (length === null) return reply(411, 'Cần gửi Content-Length.')
      if (Number(length) > (url.pathname.endsWith('/files') ? maxBytes : 524288)) {
        return reply(413, 'Nội dung vượt giới hạn.')
      }
    }
    const target = new URL('http://zeikan.internal')
    target.pathname = url.pathname
    target.search = url.search
    const forwarded = new Request(target.toString(), request)
    for (const key of ['cookie', 'forwarded', 'x-forwarded-for', 'x-forwarded-host', 'x-zeikan-client']) {
      forwarded.headers.delete(key)
    }
    // Cloudflare sets CF-Connecting-IP. Only a loopback connector can address the private origin.
    const client = request.headers.get('CF-Connecting-IP')
    if (client) forwarded.headers.set('X-Zeikan-Client', client)
    try {
      const upstream = await env.API.fetch(new Request(forwarded, { redirect: 'manual' }))
      const result = new Response(upstream.body, upstream)
      result.headers.set('Cache-Control', 'private, no-store')
      result.headers.set('Strict-Transport-Security', 'max-age=86400')
      result.headers.delete('Server')
      return result
    } catch {
      return reply(503, 'Máy chủ ZEIKAN tạm thời chưa kết nối.', { 'Retry-After': '30' })
    }
  }
}
