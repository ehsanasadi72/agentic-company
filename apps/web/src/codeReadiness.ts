import type { Checkout, GitWorktree } from './api';

export function codeReadiness(checkouts: Checkout[], trees: GitWorktree[]) {
  if (trees.some(tree => tree.state === 'ready')) return {
    label: 'Git worktree available', next: 'Select a ready worktree and an existing relative file. Model configuration, worker health and execution isolation are not verified by this check.',
  };
  if (trees.some(tree => ['queued', 'running'].includes(tree.state))) return {
    label: 'Worktree preparation pending', next: 'Open repository setup and inspect the worktree job. Refresh these options when preparation finishes.',
  };
  if (trees.some(tree => tree.state === 'failed')) return {
    label: 'Worktree needs attention', next: 'Inspect the worktree error in repository setup before an explicit retry.',
  };
  if (checkouts.some(checkout => checkout.state === 'ready')) return {
    label: 'Create an isolated worktree', next: 'A checkout is ready. Open repository setup and create a task worktree before requesting a code change.',
  };
  if (checkouts.some(checkout => ['queued', 'running'].includes(checkout.state))) return {
    label: 'Checkout preparation pending', next: 'Open repository setup and inspect the checkout job. No repository code has been executed.',
  };
  if (checkouts.some(checkout => checkout.state === 'failed')) return {
    label: 'Checkout needs attention', next: 'Inspect the Git access or credential-profile error in repository setup before an explicit retry.',
  };
  return { label: 'Prepare a checkout for code work', next: 'Open repository setup, link a repository if needed, and explicitly prepare its checkout. Advisory work can continue without Git.' };
}
