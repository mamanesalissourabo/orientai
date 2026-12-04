import { cleanup } from '@testing-library/react';

// Démonte les composants rendus entre deux tests (globals Vitest activés).
afterEach(cleanup);
