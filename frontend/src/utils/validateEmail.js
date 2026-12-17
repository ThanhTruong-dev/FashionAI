const emailInputPattern = /^[a-z0-9._+-]*(?:@[a-z0-9.-]*)?$/i;
const emailAddressPattern = /^[a-z0-9_+-]+(?:\.[a-z0-9_+-]+)*@(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$/i;

export function isEmailInputAllowed(value) {
  return emailInputPattern.test(value);
}

export default function validateEmail(value) {
  return emailAddressPattern.test(value.trim());
}
