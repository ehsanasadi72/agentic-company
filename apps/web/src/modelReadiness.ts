export const modelBlockers: Readonly<Record<string, string>> = {
  BUDGET_EXCEEDED: 'The available workspace budget cannot cover this request. Pending model reservations may still be held.',
  BUDGET_NOT_CONFIGURED: 'Configure the workspace model budget before starting.',
  CAPACITY_NOT_CONFIGURED: 'Confirm the model limits before starting.',
  PRICE_NOT_CONFIGURED: 'Confirm the model price before starting.',
  OUTPUT_LIMIT_INVALID: 'The requested output exceeds the configured model limit.',
  MODEL_NOT_CONFIGURED: 'Assign an enabled model profile.',
  MODEL_DISABLED: 'The assigned model is disabled.',
  CONNECTION_DISABLED: 'The assigned provider connection is disabled.',
  MODEL_CONNECTION_CHANGED: 'Reconfirm the model after the provider connection changed.',
  CREDENTIAL_UNAVAILABLE: 'Check the credential for the assigned provider connection.',
};
