/**
 * @typedef {'loading' | 'wizard' | 'complete'} SetupView
 */

/**
 * Decide which Setup screen to show. Completed setups stay on Setup when opened from the nav;
 * the wizard is shown on first run or when the user chooses to run setup again.
 *
 * @param {{ setupComplete?: boolean, wizardActive?: boolean, loaded?: boolean }} state
 * @returns {SetupView}
 */
export function resolveSetupView({ setupComplete = false, wizardActive = false, loaded = false }) {
  if (!loaded) return "loading";
  if (wizardActive || !setupComplete) return "wizard";
  return "complete";
}