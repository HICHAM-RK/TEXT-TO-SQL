import {rm} from 'node:fs/promises';

export default async function globalTeardown() {
  await rm('/tmp/queryproof-e2e-uploads', {recursive: true, force: true});
  await rm('/tmp/queryproof-e2e-fixtures', {recursive: true, force: true});
}
