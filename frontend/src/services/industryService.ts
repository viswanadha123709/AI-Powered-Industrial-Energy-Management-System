import api from './api';
import type { CommandAction } from '../types/consumer';
import type {
  Battery,
  IndustryDevice,
  IndustryDeviceCommand,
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

export async function fetchIndustryDevices(): Promise<IndustryDevice[]> {
  const { data } = await api.get<
    IndustryDevice[] | { results?: IndustryDevice[] }
  >(`${BASE}/devices/`);
  return unwrapList(data);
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
