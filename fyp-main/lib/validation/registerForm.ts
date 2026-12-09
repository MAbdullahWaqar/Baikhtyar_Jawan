import * as rules from "@/lib/validation/rules";
import type { Text3 } from "@/lib/i18n/text";

export type RegisterValues = {
  firstName: string;
  lastName: string;
  city: string;
  phone: string;
  cnic: string;
  email: string;
  password: string;
};

export type RegisterErrors = Partial<Record<keyof RegisterValues, Text3>>;

const RULES: Record<keyof RegisterValues, rules.Rule> = {
  firstName: rules.personName,
  lastName: rules.personName,
  city: rules.city,
  phone: rules.phone,
  cnic: rules.cnic,
  email: rules.email,
  password: rules.password,
};

export function validateField(field: keyof RegisterValues, value: string): Text3 | null {
  return RULES[field](value);
}

export function validateRegister(values: RegisterValues): RegisterErrors {
  const errors: RegisterErrors = {};
  (Object.keys(RULES) as (keyof RegisterValues)[]).forEach((field) => {
    const error = validateField(field, values[field]);
    if (error) errors[field] = error;
  });
  return errors;
}

/** What is actually sent: trimmed text and a phone number made of digits only. */
export function cleanRegisterValues(values: RegisterValues): RegisterValues {
  return {
    ...values,
    firstName: values.firstName.trim(),
    lastName: values.lastName.trim(),
    email: values.email.trim(),
    cnic: values.cnic.trim(),
    phone: rules.cleanPhone(values.phone),
  };
}

/** Field order on the page, used to focus the first problem. */
export const REGISTER_FIELD_ORDER: (keyof RegisterValues)[] = ["firstName", "lastName", "city", "phone", "cnic", "email", "password"];
