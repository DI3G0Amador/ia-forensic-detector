export function normalizeCpfCnpj(value: string): string {
  return (value || '').replace(/\D/g, '')
}

export function formatCpfCnpj(value: string): string {
  const digits = normalizeCpfCnpj(value)

  if (digits.length <= 11) {
    return digits
      .replace(/(\d{3})(\d)/, '$1.$2')
      .replace(/(\d{3})(\d)/, '$1.$2')
      .replace(/(\d{3})(\d{1,2})$/, '$1-$2')
  }

  return digits
    .slice(0, 14)
    .replace(/(\d{2})(\d)/, '$1.$2')
    .replace(/(\d{3})(\d)/, '$1.$2')
    .replace(/(\d{3})(\d)/, '$1/$2')
    .replace(/(\d{4})(\d{1,2})$/, '$1-$2')
}

function allEqualDigits(value: string): boolean {
  return /^([0-9])\1+$/.test(value)
}

function isValidCpf(cpf: string): boolean {
  if (cpf.length !== 11 || allEqualDigits(cpf)) return false

  let sum = 0
  for (let i = 0; i < 9; i++) sum += Number(cpf[i]) * (10 - i)
  let dv1 = (sum * 10) % 11
  if (dv1 === 10) dv1 = 0
  if (dv1 !== Number(cpf[9])) return false

  sum = 0
  for (let i = 0; i < 10; i++) sum += Number(cpf[i]) * (11 - i)
  let dv2 = (sum * 10) % 11
  if (dv2 === 10) dv2 = 0
  return dv2 === Number(cpf[10])
}

function isValidCnpj(cnpj: string): boolean {
  if (cnpj.length !== 14 || allEqualDigits(cnpj)) return false

  const weights1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
  const weights2 = [6, ...weights1]

  let sum = 0
  for (let i = 0; i < 12; i++) sum += Number(cnpj[i]) * weights1[i]
  let dv1 = sum % 11
  dv1 = dv1 < 2 ? 0 : 11 - dv1
  if (dv1 !== Number(cnpj[12])) return false

  sum = 0
  for (let i = 0; i < 13; i++) sum += Number(cnpj[i]) * weights2[i]
  let dv2 = sum % 11
  dv2 = dv2 < 2 ? 0 : 11 - dv2
  return dv2 === Number(cnpj[13])
}

export function isValidCpfCnpj(value: string): boolean {
  const digits = normalizeCpfCnpj(value)
  if (digits.length === 11) return isValidCpf(digits)
  if (digits.length === 14) return isValidCnpj(digits)
  return false
}
