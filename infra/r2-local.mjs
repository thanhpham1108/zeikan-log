// Local R2 only. Miniflare persists the same object API without a cloud subscription.
import { Miniflare, convertV4MiniflareOptions } from 'miniflare'
import { readFileSync } from 'node:fs'
import path from 'node:path'
const state = path.resolve(process.env.ZEIKAN_STATE || '.local')
const token = readFileSync(path.join(state, 'r2.token'), 'utf8').trim()
if (token.length < 32) throw Error('Missing local storage credential')
const mf = new Miniflare(convertV4MiniflareOptions({
  modules: true, scriptPath: path.resolve('infra/r2-bridge.mjs'),
  compatibilityDate: '2025-09-01', host: '127.0.0.1',
  port: Number(process.env.ZEIKAN_R2_PORT || '18091'),
  r2Buckets: ['DOCUMENTS'], resourcePersistencePath: path.join(state,'r2'),
  cf: false, logRequests: false,
  bindings: {LOCAL_TOKEN: token}, outboundService: () => new Response(null, {status:403})
}))
await mf.ready
console.log('R2 local ready on loopback')
for (const name of ['SIGINT','SIGTERM']) process.on(name, async () => {
  await mf.dispose()
  process.exit(0)
})
