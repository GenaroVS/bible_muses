import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from './App';

describe('App', () => {
  it('shows hello world message', () => {
    render(<App />);
    expect(screen.getByRole('heading', { name: /hello world/i })).toBeVisible();
    expect(screen.getByText(/starter is ready/i)).toBeVisible();
  });
});
