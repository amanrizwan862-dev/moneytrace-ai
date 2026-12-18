import { expect, test } from '@playwright/test'

test.use({ channel: 'msedge', baseURL: process.env.MONEYTRACE_TEST_URL ?? 'http://127.0.0.1:5173' })

test('uploads, maps, reviews, imports, selects and deletes a CSV dataset', async ({ page }) => {
  await page.goto('/datasets')
  await page.getByLabel('Email address').fill('demo@moneytrace-demo.org')
  await page.getByLabel('Password', { exact: true }).fill('MoneyTrace-Demo-2026')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Datasets' }).click()
  const filename = 'synthetic-upload-test.csv'
  await page.getByLabel('Transaction file').setInputFiles({
    name: filename, mimeType: 'text/csv',
    buffer: Buffer.from('Posting day,From,To,Amount,Ref\n2026-01-01,001,002,10.5,one\n2026-01-02,002,003,-20,two\n'),
  })
  await expect(page.getByRole('heading', { name: `Preview · ${filename}` })).toBeVisible()
  await expect(page.getByRole('cell', { name: '001', exact: true })).toBeVisible()
  await page.getByLabel('Transaction timestamp').selectOption('Posting day')
  await page.getByRole('button', { name: 'Review data quality' }).click()
  await expect(page.getByRole('cell', { name: 'Amount must be positive with at most six decimal places' })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Import transactions' })).toBeDisabled()
  await page.getByRole('checkbox', { name: 'Exclude the flagged rows and import the valid rows' }).check()
  await page.getByRole('button', { name: 'Import transactions' }).click()
  await expect(page.getByRole('status')).toContainText('1 valid row imported')
  const entry = page.getByRole('row').filter({ hasText: filename })
  await entry.getByRole('button', { name: 'Select', exact: true }).click()
  await expect(entry).toContainText('Selected')
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Overview' }).click()
  await expect(page.getByRole('region', { name: 'Dataset status' }).getByText(filename, { exact: true })).toBeVisible()
  await expect(page.locator('.metric-card').filter({ hasText: 'Total transactions' })).toContainText('1')
  await page.getByRole('button', { name: 'Run analysis', exact: true }).click()
  await expect(page.getByText(/Isolation Forest needs at least 12 transactions/)).toBeVisible({ timeout: 25_000 })
  await page.getByRole('navigation', { name: 'Workspace' }).getByRole('link', { name: 'Datasets' }).click()
  await page.getByRole('button', { name: `Delete ${filename}` }).click()
  await page.getByRole('button', { name: 'Delete dataset' }).click()
  await expect(page.getByRole('status')).toContainText('Dataset deleted.')
  await expect(page.getByText(filename, { exact: true })).toHaveCount(0)
})
