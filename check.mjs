import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const validator = fileURLToPath(new URL('./scripts/directory.py', import.meta.url));
execFileSync('python3', [validator], { stdio: 'inherit' });
const registry = fileURLToPath(new URL('./scripts/clawhub.py', import.meta.url));
execFileSync('python3', [registry], { stdio: 'inherit' });
