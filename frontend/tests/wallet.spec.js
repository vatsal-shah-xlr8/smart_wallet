import { expect, test } from '@playwright/test';

test('wallet actions use short names and balances appear only on request', async ({ page }) => {
  await page.goto('/');
  const panel = (heading) => page.locator('section').filter({
    has: page.getByRole('heading', { name: heading, exact: true }),
  });
  const create = panel('Create account');
  const deposit = panel('Deposit');
  const transfer = panel('Transfer');
  const read = panel('Read balance');

  async function createAccount() {
    await create.getByRole('button', { name: 'Create account' }).click();
    const result = create.getByRole('status');
    await expect(result).toHaveText(/^Account created: w-[0-9a-f]{8}$/);
    return (await result.textContent()).split(' ').at(-1);
  }

  const source = await createAccount();
  const destination = await createAccount();
  expect(source).not.toEqual(destination);
  await expect(read.getByRole('status')).toHaveCount(0);

  await deposit.getByLabel('Account name').fill(source);
  await deposit.getByLabel('Amount (paise)').fill('300');
  await deposit.getByRole('button', { name: 'Deposit' }).click();
  await expect(deposit.getByRole('status')).toHaveText('Deposit complete.');

  await transfer.getByLabel('From account name').fill(source);
  await transfer.getByLabel('To account name').fill(destination);
  await transfer.getByLabel('Amount (paise)').fill('125');
  await transfer.getByRole('button', { name: 'Transfer' }).click();
  await expect(transfer.getByRole('status')).toHaveText('Transfer complete.');
  await expect(page.getByText(/^(125|175|300) paise$/)).toHaveCount(0);

  await transfer.getByLabel('Amount (paise)').fill('176');
  await transfer.getByRole('button', { name: 'Transfer' }).click();
  await expect(transfer.getByRole('alert')).toHaveText('Insufficient funds');

  await page.reload();
  await read.getByLabel('Account name').fill(destination);
  await read.getByRole('button', { name: 'Read balance' }).click();
  await expect(read.getByRole('status')).toHaveText(`${destination}: 125 paise`);
  await read.getByLabel('Account name').fill(source);
  await expect(read.getByRole('status')).toHaveCount(0);
  await read.getByRole('button', { name: 'Read balance' }).click();
  await expect(read.getByRole('status')).toHaveText(`${source}: 175 paise`);
});
