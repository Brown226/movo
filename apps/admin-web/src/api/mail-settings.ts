import { apiClient } from './client';

export type MailSecurityMode = 'none' | 'ssl' | 'starttls';

export interface MailSettings {
  enabled: boolean;
  host: string;
  port: number;
  security: MailSecurityMode;
  verifyTls: boolean;
  username: string;
  passwordConfigured: boolean;
  fromEmail: string;
  fromName: string;
  codeTtlSeconds: number;
  updatedAt: string;
  configured: boolean;
}

export interface MailSettingsPayload {
  enabled: boolean;
  host: string;
  port: number;
  security: MailSecurityMode;
  verifyTls: boolean;
  username: string;
  password: string;
  clearPassword: boolean;
  fromEmail: string;
  fromName: string;
  codeTtlSeconds: number;
}

export interface MailTestResult {
  ok: boolean;
  stage: string;
  message: string;
}

export async function fetchMailSettings() {
  const { data } = await apiClient.get<MailSettings>('/api/settings/mail');
  return data;
}

export async function saveMailSettings(payload: MailSettingsPayload) {
  const { data } = await apiClient.put<MailSettings>('/api/settings/mail', payload, { timeout: 30000 });
  return data;
}

export async function testMailSettings(toEmail: string, settings?: MailSettingsPayload) {
  const { data } = await apiClient.post<MailTestResult>(
    '/api/settings/mail/test',
    settings ? { toEmail, settings } : { toEmail },
    { timeout: 40000 },
  );
  return data;
}