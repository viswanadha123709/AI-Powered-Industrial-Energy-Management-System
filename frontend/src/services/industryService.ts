import api from './api';
import type { CommandAction } from '../types/consumer';
import type {
  Battery,
  IndustryConsumerSummary,
  IndustryDevice,
  IndustryDeviceCommand,
  IndustryDeviceDetail,
  IndustrySystemOverview,
  ProducerProfile,
} from '../types/industry';

const BASE = '/api/producer';

function unwrapList<T>(data: T[] | { results?: T[] }): T[] {
  if (Array.isArray(data)) {
    return data;
  }
  if (data && Array.isArray(data.results)) {
    return data.results;
  }
  return [];
}

export async function fetchProducers(): Promise<ProducerProfile[]> {
  const { data } = await api.get<ProducerProfile[] | { results?: ProducerProfile[] }>(
    `${BASE}/producers/`
  );
  return unwrapList(data);
}

export async function createProducer(name: string): Promise<ProducerProfile> {
  const { data } = await api.post<ProducerProfile>(`${BASE}/producers/`, { name });
  return data;
}

export async function fetchBatteries(): Promise<Battery[]> {
  const { data } = await api.get<Battery[] | { results?: Battery[] }>(
    `${BASE}/batteries/`
  );
  return unwrapList(data);
}

export async function fetchIndustryOverview(): Promise<IndustrySystemOverview> {
  const { data } = await api.get<IndustrySystemOverview>(
    `${BASE}/devices/overview/`
  );
  return data;
}

export async function fetchIndustryConsumers(): Promise<IndustryConsumerSummary[]> {
  const { data } = await api.get<
    IndustryConsumerSummary[] | { results?: IndustryConsumerSummary[] }
  >(`${BASE}/consumers/`);
  return unwrapList(data);
}

export async function fetchIndustryDevices(): Promise<IndustryDevice[]> {
  const { data } = await api.get<
    IndustryDevice[] | { results?: IndustryDevice[] }
  >(`${BASE}/devices/`);
  return unwrapList(data);
}

export async function fetchIndustryDeviceDetail(
  deviceId: number | string
): Promise<IndustryDeviceDetail> {
  const { data } = await api.get<IndustryDeviceDetail>(
    `${BASE}/devices/${deviceId}/`
  );
  return data;
}

export async function approveIndustryDevice(
  deviceId: number
): Promise<IndustryDeviceDetail> {
  const { data } = await api.post<IndustryDeviceDetail>(
    `${BASE}/devices/${deviceId}/approve/`
  );
  return data;
}

export async function rejectIndustryDevice(
  deviceId: number
): Promise<IndustryDeviceDetail> {
  const { data } = await api.post<IndustryDeviceDetail>(
    `${BASE}/devices/${deviceId}/reject/`
  );
  return data;
}

export async function stopIndustryDevice(
  deviceId: number
): Promise<IndustryDeviceCommand> {
  const { data } = await api.post<IndustryDeviceCommand>(
    `${BASE}/devices/${deviceId}/stop/`
  );
  return data;
}

export async function restoreIndustryDevice(
  deviceId: number
): Promise<IndustryDeviceCommand> {
  const { data } = await api.post<IndustryDeviceCommand>(
    `${BASE}/devices/${deviceId}/restore/`
  );
  return data;
}

export async function sendDevicePowerCommand(
  deviceId: number,
  command: CommandAction
): Promise<IndustryDeviceCommand> {
  const { data } = await api.post<IndustryDeviceCommand>(
    `${BASE}/devices/${deviceId}/power/`,
    { command }
  );
  return data;
}
