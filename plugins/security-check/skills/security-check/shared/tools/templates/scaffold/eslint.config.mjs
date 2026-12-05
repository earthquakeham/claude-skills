// ESLint flat config (TypeScript). 설치: pnpm add -D eslint @eslint/js typescript-eslint
import js from '@eslint/js';
import tseslint from 'typescript-eslint';

export default tseslint.config(
  { ignores: ['**/node_modules/**', '**/dist/**', '**/build/**', '**/.expo/**'] },
  js.configs.recommended,
  ...tseslint.configs.recommended,
);
