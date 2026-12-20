import { test, expect } from '@playwright/test'

test('Trang giới thiệu mở được khi máy chủ nghiệp vụ ngoại tuyến', async ({ page }) => {
  const calls: string[] = []
  await page.route('**/api/v1/**', (route) => {
    calls.push(route.request().url())
    return route.abort()
  })
  await page.goto('/')
  await expect(page.locator('h1')).toContainText('Giải pháp logistics')
  await expect(page.locator('input[type=password]')).toHaveCount(0)
  await page.getByRole('link', { name: 'Khám phá giải pháp' }).click()
  await expect(page.getByRole('status')).toContainText('Lệch 2 chiếc')
  await page.getByRole('button', { name: 'Thử phiếu đóng gói đã sửa' }).click()
  await expect(page.getByRole('status')).toContainText('đã khớp')
  await page.getByRole('button', { name: 'Tra cứu mã HS', exact: true }).click()
  await page.getByRole('button', { name: 'Robusta' }).click()
  await expect(page.locator('.demo-hs-result')).toContainText('09011130')
  await page.reload()
  await expect(page.getByRole('button', { name: 'Tra cứu mã HS', exact: true })).toHaveAttribute(
    'aria-expanded',
    'true',
  )
  await page.getByRole('banner').getByRole('link', { name: 'Thử tạo tờ khai' }).click()
  await expect(page.locator('input[type=password]')).toBeVisible()
  await expect(page.locator('.upgrade-info')).toContainText('đang được nâng cấp')
  await page.getByRole('link', { name: 'Trang chủ' }).click()
  await expect(page.locator('#trang-chu')).toBeVisible()
  expect(calls).toEqual([])
})

test('Hướng dẫn công khai · phát theo chương, không tải video trước khi xem', async ({ page }) => {
  const apiRequests: string[] = []
  const videos: string[] = []
  // Reproduce a static host that sends the entire clip even for byte range requests.
  await page.route('**/huong-dan.mp4', (route) =>
    route.fulfill({ status: 200, contentType: 'video/mp4', path: 'public/huong-dan.mp4' }),
  )
  page.on('request', (request) => {
    if (request.url().includes('/api/v1/')) apiRequests.push(request.url())
    if (request.url().endsWith('.mp4')) videos.push(request.url())
  })
  await page.goto('/')
  await page.getByRole('link', { name: 'Xem hướng dẫn' }).click()
  await expect(page).toHaveURL(/#huong-dan$/)
  const guide = page.locator('#huong-dan')
  const video = guide.locator('video')
  await expect(guide.getByRole('heading')).toContainText('Từ chứng từ đến bản nháp')
  expect(videos).toEqual([])
  await guide.getByRole('button', { name: /Tra cứu mã HS/ }).click()
  await expect.poll(() => video.evaluate((v) => v.currentTime)).toBeGreaterThan(27)
  await expect(video).toHaveJSProperty('duration', 50)
  await expect(guide.locator('[aria-current=step]')).toContainText('Tra cứu mã HS')
  await guide.getByRole('button', { name: /Kiểm tra chứng từ/ }).click()
  await expect(guide.locator('[aria-current=step]')).toContainText('Kiểm tra chứng từ')
  await expect.poll(() => video.evaluate((v) => v.currentTime)).toBeGreaterThan(11.2)
  await guide.getByRole('button', { name: /Hoàn tất bản nháp/ }).click()
  await expect.poll(() => video.evaluate((v) => v.currentTime)).toBeGreaterThan(39.2)
  expect(videos).toHaveLength(1)
  await guide.locator('summary').click()
  await expect(guide.locator('dl')).toContainText('DEMO-BL-10')
  expect(apiRequests).toEqual([])
})

test('Điện thoại · vẫn đọc được hướng dẫn khi video không tải được', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 720 })
  await page.route('**/huong-dan.mp4', (route) => route.abort())
  await page.goto('/#huong-dan')
  const guide = page.locator('#huong-dan')
  await guide.getByRole('button', { name: /Phát video hướng dẫn/ }).click()
  await expect(guide.getByRole('status')).toContainText('đọc hướng dẫn từng bước')
  await expect(guide.locator('li')).toHaveCount(4)
  await guide.locator('summary').click()
  await expect(guide.locator('dl')).toBeVisible()
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBe(true)
  await page.unroute('**/huong-dan.mp4')
  await guide.getByRole('button', { name: 'Thử phát lại video' }).click()
  await expect.poll(() => guide.locator('video').evaluate((v) => v.currentTime)).toBeGreaterThan(0)
})

test('Điện thoại · chuyển ảnh và mở phần hỏi đáp bằng tiếng Việt', async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 760 })
  await page.goto('/')
  await page.getByRole('button', { name: 'Trang trước' }).click()
  await expect(page.locator('.port-city')).toHaveText('Seattle')
  await page.getByRole('button', { name: 'Trình đơn' }).click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'vi')
  await page.getByRole('link', { name: 'Hỏi đáp' }).click()
  await page.locator('summary').last().click()
  await expect(page.locator('details[open] p')).toBeVisible()
  expect(await page.evaluate(() => document.body.scrollWidth <= innerWidth)).toBe(true)
})
