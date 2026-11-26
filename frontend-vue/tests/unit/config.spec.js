import { describe, it, expect } from 'vitest';
import { BACKEND_HOST } from '@/config';

describe('config.BACKEND_HOST', () => {
  it('defaults to localhost:5000 when no env override is set', () => {
    // vitest non imposta VITE_BACKEND_HOSTNAME, quindi deve valere il default
    expect(BACKEND_HOST).toBe('localhost:5000');
  });
});
