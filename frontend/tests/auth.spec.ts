import { expect, test } from '@playwright/test'

test.use({ channel: 'msedge', baseURL: process.env.MONEYTRACE_TEST_URL ?? 'http://127.0.0.1:5173' })

test('signs in through the API proxy, restores a session and logs out', async ({ page }) => {
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
  await page.getByLabel('Email address').fill('demo@moneytrace-demo.org')
  await page.getByLabel('Password', { exact: true }).fill('MoneyTrace-Demo-2026')
  await page.getByRole('checkbox', { name: 'Remember me' }).check()
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'AML Command Center' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'AML Command Center' })).toBeVisible()
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page).toHaveURL(/\/login$/)
  await page.goto('/')
  await expect(page).toHaveURL(/\/login$/)
})

test('opens every workspace page and keeps the mobile navigation usable', async ({ page }, testInfo) => {
  await page.setViewportSize({ width: 1440, height: 1000 })
  await page.goto('/')
  await page.getByLabel('Email address').fill('demo@moneytrace-demo.org')
  await page.getByLabel('Password', { exact: true }).fill('MoneyTrace-Demo-2026')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'AML Command Center' })).toBeVisible()
  await expect(page.getByRole('region', { name: 'Dataset status' })).toBeVisible()
  await page.screenshot({ path: testInfo.outputPath('dashboard-desktop.png'), fullPage: true, animations: 'disabled' })
  const menu = page.getByRole('navigation', { name: 'Workspace' })
  for (const [link, heading] of [
    ['Datasets', 'Dataset Upload Center'],
    ['Transactions', 'Transaction Explorer'],
    ['Suspicious accounts', 'Suspicious Accounts'],
    ['Money flow network', 'Money Flow Network'],
    ['Pattern detection', 'Suspicious Pattern Detection'],
    ['Investigation center', 'Investigation Center'],
    ['Risk analytics', 'Risk Analytics'],
    ['Reports', 'Reports'],
    ['Settings', 'Settings'],
  ]) {
    await menu.getByRole('link', { name: link, exact: true }).click()
    await expect(page.getByRole('heading', { name: heading, exact: true })).toBeVisible()
  }
  await menu.getByRole('link', { name: 'Overview', exact: true }).click()
  await page.setViewportSize({ width: 768, height: 1024 })
  await expect(menu).toBeHidden()
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await expect(menu).toBeVisible()
  await menu.getByRole('link', { name: 'Money flow network' }).click()
  await expect(page.getByRole('heading', { name: 'Money Flow Network' })).toBeVisible()
  await expect(menu).toBeHidden()
  await page.getByRole('button', { name: 'Open navigation' }).click()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})
