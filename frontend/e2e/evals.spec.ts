import { expect, test } from '@playwright/test'

import { ADMIN, login, shot } from './helpers'

test('an admin sees where the system stands and can open the report behind a number', async ({ page }) => {
  await login(page, ADMIN)
  await page.goto('/admin/evals')

  // the saved results of the repository, mounted from eval/
  await expect(page.getByTestId('suite-row').first()).toBeVisible()
  await expect(page.getByRole('table', { name: 'Results by kind of image' })).toBeVisible()
  await shot(page, '16-admin-evals')

  await page.getByRole('tab', { name: 'Automation vs risk' }).click()
  await expect(page.getByRole('columnheader', { name: 'settle automatically' }).first()).toBeVisible()
  await shot(page, '17-admin-automation')

  await page.getByRole('tab', { name: 'Summary' }).click()
  await page.getByRole('button', { name: 'Held-out' }).click()
  await expect(page.locator('article table').first()).toBeVisible()
  await shot(page, '18-admin-eval-report')
})
