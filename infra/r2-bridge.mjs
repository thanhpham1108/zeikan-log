export default {
  async fetch(request, env) {
    if (request.headers.get('Authorization') !== 'Bearer ' + env.LOCAL_TOKEN) {
      return new Response(null, {status:403})
    }
    const key = new URL(request.url).pathname.slice(1)
    if (key === 'health') return new Response(null, {status:204})
    if (!/^org\/[a-f0-9-]{36}\/[a-f0-9]{64}$/.test(key)) return new Response(null, {status:400})
    if (request.method === 'PUT' && request.body) {
      await env.DOCUMENTS.put(key,request.body)
      return new Response(null, {status:204})
    }
    if (request.method === 'GET') {
      const file = await env.DOCUMENTS.get(key)
      return new Response(file?.body || null, {status:file ? 200 : 404})
    }
    return new Response(null, {status:405})
  }
}
