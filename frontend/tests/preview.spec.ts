import { test, expect, type Page } from '@playwright/test'
import { readFileSync } from 'node:fs'
import { formValue, value, obs } from '../src/fields'

const loginFile = process.env.ZEIKAN_E2E_LOGIN || ''
if (
  !/^http:\/\/127\.0\.0\.1:\d+$/.test(process.env.ZEIKAN_E2E_URL || '') ||
  !/^\/tmp\/zeikan-web-[a-zA-Z0-9_-]+\/state\/login\.json$/.test(loginFile)
) {
  throw Error('Use npm test to start the isolated database and login.')
}
const btn = (p: Page, name: string) => p.getByRole('button', { name, exact: true })
const browserErrors: string[] = []
test.beforeEach(async ({ page }) => {
  browserErrors.length = 0
  page.on('pageerror', (e) => browserErrors.push(e.message))
  page.on('response', (response) => {
    if (response.status() >= 500) browserErrors.push(String(response.status()))
  })
  await page.goto('/')
  await page.getByRole('banner').getByRole('link', { name: 'Thử tạo tờ khai' }).click()
  await page.getByLabel('Điền từ tệp login.json').setInputFiles(loginFile)
  await expect(page.locator('input[name=username]')).not.toHaveValue('')
  await btn(page, 'Đăng nhập').click()
  await expect(page.getByRole('heading', { name: 'Tạo tờ khai hải quan' })).toBeVisible()
})
test.afterEach(() => expect(browserErrors).toEqual([]))

async function confirm(page: Page, reason = 'Đã đối chiếu chứng từ mẫu') {
  const modal = page.getByRole('dialog')
  if (reason) await modal.getByLabel('Lý do xác nhận').fill(reason)
  await modal.getByRole('button', { name: 'Xác nhận', exact: true }).click()
  await expect(modal).toHaveCount(0)
}
async function start(page: Page, exp = false) {
  if (exp) await btn(page, 'Xuất khẩu').click()
  await btn(page, 'Dùng tệp mẫu').click()
  await page.getByRole('button', { name: 'Tạo hồ sơ và gửi 1 tệp' }).click()
  await expect(page.getByRole('heading', { name: exp ? /^XK-/ : /^NK-/ })).toBeVisible()
  await expect(btn(page, 'Chọn hóa đơn')).toBeVisible()
}
async function choose(page: Page) {
  await btn(page, 'Chọn hóa đơn').click()
  await confirm(page)
  await expect(page.locator('.line-card')).toContainText('Áo thun nam')
}
async function fillHeader(page: Page) {
  await btn(page, 'Sửa thông tin').click()
  const data: Record<string, string> = {
    as_of: '2026-12-19',
    customs_office: 'Demo Hải quan',
    exporter_country: 'VN',
    importer_country: 'SG',
    exporter_address: 'Đường số 1',
    importer_address: 'Đường số 2',
    importer_code: 'DEMO-NK',
    invoice_kind: 'Thương mại',
    incoterm: 'FOB',
    warehouse_code: 'KHO-01',
    port_of_loading: 'Cát Lái',
    port_of_discharge: 'Singapore',
    vessel: 'Demo Ship',
    eta: '2026-12-30',
    bill_kind: 'Vận đơn chính',
    bl_number: 'DEMO-BL-10',
    total_packages: '2',
    package_unit: 'CTN',
    weight_unit: 'KG',
    gross_weight: '7',
    invoice_number: 'DEMO-2026-01',
    invoice_date: '2026-12-10',
    exporter: 'Sample Trading',
    importer: 'Sample Retail',
    currency: 'USD',
    total_amount: '360',
  }
  for (const [name, value] of Object.entries(data)) {
    const control = page.locator('#edit-' + name)
    if (!(await control.inputValue())) await control.fill(value)
  }
  for (const name of ['container_required', 'permit_required', 'origin_proof_required']) {
    await page.locator('#edit-' + name).selectOption('false')
  }
  await page.getByLabel('Lý do chỉnh sửa').fill('Bổ sung thông tin mẫu để kiểm thử')
  await page.getByRole('button', { name: /Lưu thay đổi/ }).click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.locator('.data-grid').first()).toContainText('Demo Hải quan')
}
async function confirmHS(page: Page) {
  await page.getByLabel('Căn cứ xác nhận').fill('Theo thuộc tính áo thun nam dệt kim trong ví dụ')
  await btn(page, 'Xác nhận cho dòng này').click()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.locator('.line-hs')).toContainText('61091010')
  await expect(page.locator('.line-hs')).toContainText('Đã xác nhận')
}

test('Nhập khẩu · đối chiếu nguồn, trùng tệp, bổ sung, chat, xác nhận và mở lại', async ({ page }) => {
  await start(page)
  await btn(page, 'Xem nguồn').click()
  await expect(page.getByRole('dialog')).toContainText('DEMO-2026-01')
  await btn(page, 'Đóng').click()
  const download = page.waitForEvent('download')
  await btn(page, 'Tải về zeikan-sample.xlsx').click()
  const received = await (await download).path()
  expect(readFileSync(received).equals(readFileSync('public/zeikan-sample.xlsx'))).toBe(true)
  await btn(page, 'Thêm tệp').click()
  await page.getByLabel('Chọn chứng từ').setInputFiles('public/zeikan-sample.xlsx')
  await btn(page, 'Gửi tệp').click()
  await expect(page.locator('.file-card')).toContainText('2 lần nhận')
  await expect(page.locator('.invoice-row')).toHaveCount(1)
  await choose(page)
  await expect(btn(page, 'Hoàn tất bản nháp')).toHaveCount(0)
  await fillHeader(page)
  await btn(page, 'Hỏi HS Code').click()
  await expect(page.locator('#hs-question')).toHaveValue(/Áo thun nam/)
  await btn(page, 'Gửi').click()
  await page
    .locator('.candidate')
    .filter({ hasText: '61091010' })
    .getByRole('button', { name: 'Áp vào dòng' })
    .click()
  await confirmHS(page)
  await btn(page, 'Lịch sử HS dòng 1').click()
  await expect(page.getByRole('dialog')).toContainText('Từ hội thoại')
  await btn(page, 'Đóng').click()
  await btn(page, 'Đối soát').click()
  await expect(page.getByRole('heading', { name: 'Đã xử lý các mục bắt buộc' })).toBeVisible()
  await btn(page, 'Hoàn tất bản nháp').click()
  await confirm(page, '')
  await expect(btn(page, 'Mở lại')).toBeVisible()
  await expect(btn(page, 'Sửa thông tin')).toHaveCount(0)
  await page.reload()
  await btn(page, 'Mở lại').click()
  await confirm(page)
  await btn(page, 'Lịch sử').click()
  await expect(page.locator('.history-row').first()).toContainText('Mở lại tờ khai')
  await btn(page, 'Đăng xuất').click()
  await expect(page.locator('#trang-chu')).toBeVisible()
  expect(await page.evaluate(() => sessionStorage.length)).toBe(0)
})

test('Xuất khẩu · mã đã biết, điều kiện áp dụng và phiên bản cũ', async ({ page }) => {
  await start(page, true)
  await choose(page)
  await btn(page, 'Nhập mã HS').click()
  await page.getByRole('dialog').getByLabel('Mã HS').fill('61091010')
  await btn(page, 'Tra mã').click()
  await confirmHS(page)
  await btn(page, 'Sửa thông tin').click()
  await expect(page.locator('#edit-etd').locator('..')).toContainText('*')
  await expect(page.locator('#edit-eta').locator('..')).not.toContainText('*')
  await page.locator('#edit-container_required').selectOption('true')
  await expect(page.locator('#edit-container_number').locator('..')).toContainText('*')
  await page.locator('#edit-as_of').fill('2026-12-19')
  await expect(page.getByRole('dialog')).toContainText('xác nhận lại mã HS')
  await page.getByLabel('Lý do chỉnh sửa').fill('Ghi ngày khai mẫu')
  await page.getByRole('button', { name: /Lưu thay đổi/ }).click()
  await expect(page.locator('.line-hs')).toContainText('Chờ xác nhận')
  await btn(page, 'Sửa thông tin').click()
  await page.locator('#edit-vessel').fill('Dữ liệu cũ')
  await page.getByLabel('Lý do chỉnh sửa').fill('Sửa đồng thời')
  const other = await page.context().newPage()
  await other.goto(page.url())
  await other.getByLabel('Điền từ tệp login.json').setInputFiles(loginFile)
  await expect(other.locator('input[name=username]')).not.toHaveValue('')
  await btn(other, 'Đăng nhập').click()
  await btn(other, 'Sửa thông tin').click()
  await other.locator('#edit-vessel').fill('Dữ liệu mới')
  await other.getByLabel('Lý do chỉnh sửa').fill('Sửa từ thẻ khác')
  await other.getByRole('button', { name: /Lưu thay đổi/ }).click()
  await expect(other.locator('.panel').first()).toContainText('Dữ liệu mới')
  await other.close()
  await page.getByRole('button', { name: /Lưu thay đổi/ }).click()
  await btn(page, 'Bỏ sửa và tải lại').click()
  await expect(page.locator('.panel').first()).toContainText('Dữ liệu mới')
})

test('Điện thoại · tra HS độc lập, lịch sử và tệp sai định dạng', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 740 })
  await page
    .getByLabel('Chọn chứng từ')
    .setInputFiles({ name: 'login.json', mimeType: 'application/json', buffer: Buffer.from('{}') })
  await expect(page.getByRole('alert')).toContainText('không đúng định dạng')
  await btn(page, 'HS Code').click()
  await btn(page, 'Tra mã HS 0101.21.00').click()
  await page.locator('#hs-question').press('Enter')
  await expect(page.locator('.code')).toHaveText('01012100')
  await expect(page.locator('.candidate-source a')).toHaveAttribute('href', /^https:\/\/g7.cdnchinhphu.vn\//)
  await page.reload()
  await expect(page.locator('.code')).toHaveText('01012100')
  expect(await page.locator('.workspace').evaluate((el) => el.scrollWidth <= el.clientWidth)).toBe(true)
  await btn(page, 'Mở thanh bên').click()
  await expect(page.locator('.recent-row.chosen')).toBeVisible()
  await btn(page, 'Đăng xuất').click()
  await expect(page.locator('#trang-chu')).toBeVisible()
})

test('Giữ nguyên mã, sửa số rất nhỏ và nhập lại hóa đơn sau khi loại dòng cuối', async ({ page }) => {
  const identifiers = ['012.100', '012.10', '012.1']
  expect(identifiers.map((number) => obs({ value: number }))).toEqual(identifiers)
  expect(identifiers.map((number) => value(number, 'invoice_number'))).toEqual(identifiers)
  expect(formValue('unit_price', '0E-10')).toBe('0')
  expect(formValue('amount', '1.0E-9')).toBe('0.000000001')
  expect(formValue('amount', '98765432109876543210.1234567890')).toBe('98765432109876543210.123456789')
  await start(page)
  await choose(page)
  await btn(page, 'Sửa dòng').click()
  await page.locator('#edit-item_number').fill('012.100')
  await page.locator('#edit-unit_price').fill('0')
  await page.locator('#edit-amount').fill('0.0000000010')
  await page.getByLabel('Lý do chỉnh sửa').fill('Thử giá nhỏ và mã có số 0')
  await page.getByRole('button', { name: /Lưu thay đổi/ }).click()
  await expect(page.locator('.line-card')).toContainText('012.100')
  await btn(page, 'Sửa dòng').click()
  await expect(page.locator('#edit-unit_price')).toHaveValue('0')
  await expect(page.locator('#edit-amount')).toHaveValue('0.000000001')
  await page.locator('#edit-unit').fill('CÁI')
  await page.getByLabel('Lý do chỉnh sửa').fill('Chỉ sửa đơn vị')
  const change = page.waitForRequest((r) => r.method() === 'PATCH' && r.url().includes('/lines/'))
  await page.getByRole('button', { name: /Lưu thay đổi/ }).click()
  expect((await change).postDataJSON().fields).toEqual({ unit: 'CÁI' })
  await expect(page.locator('.line-card')).toContainText('CÁI')
  await btn(page, 'Loại dòng 1').click()
  await confirm(page)
  await expect(page.locator('.line-card')).toHaveCount(0)
  await page.locator('.tabbar').getByRole('button', { name: 'Chứng từ' }).click()
  await btn(page, 'Làm mới từ hóa đơn').click()
  const restore = page.getByRole('checkbox', { name: /Nhập lại 1 dòng/ })
  await expect(restore).not.toBeChecked()
  await restore.check()
  await confirm(page)
  await expect(page.locator('.line-card')).toHaveCount(1)
  await expect(page.locator('.line-card')).toContainText('TS-01')
})
