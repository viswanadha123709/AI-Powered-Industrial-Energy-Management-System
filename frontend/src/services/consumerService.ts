import api from './api';
import type {
  AlertItem,
  Appliance,
  ApplianceThreshold,
  ChannelLiveState,
  CreateAppliancePayload,
  CreateChannelPayload,
  CreateCommandPayload,
  CreateDevicePayload,
  CreateDeviceResponse,
  DailyEnergySummary,
  Device,
  DeviceChannel,
  DeviceCommand,
  DeviceLiveState,
  FaultEvent,
  MonthlyEnergySummary,
  SensorReading,
  UpdateAppliancePayload,
  UpdateChannelPayload,
  UpsertThresholdPayload,
} from '../types/consumer';

const BASE = '/api/consumer';

function unwrapList<T>(data: T[] | { results?: T[] }): T[] {
  if (Array.isArray(data)) {
    return data;
  }
  if (data && Array.isArray(data.results)) {
    return data.results;
  }
  return [];
}

// Devices
export async function fetchDevices(): Promise<Device[]> {
  const { data } = await api.get<Device[] | { results?: Device[] }>(`${BASE}/devices/`);
  return unwrapList(data);
}

export async function createDevice(
  payload: CreateDevicePayload
): Promise<CreateDeviceResponse> {
  const { data } = await api.post<CreateDeviceResponse>(`${BASE}/devices/`, payload);
  return data;
}

export async function deleteDevice(id: number): Promise<void> {
  await api.delete(`${BASE}/devices/${id}/`);
}

// Device Channels
export async function fetchChannels(): Promise<DeviceChannel[]> {
  const { data } = await api.get<DeviceChannel[] | { results?: DeviceChannel[] }>(
    `${BASE}/channels/`
  );
  return unwrapList(data);
}

export async function createChannel(
  payload: CreateChannelPayload
): Promise<DeviceChannel> {
  const { data } = await api.post<DeviceChannel>(`${BASE}/channels/`, payload);
  return data;
}

export async function updateChannel(
  id: number,
  payload: UpdateChannelPayload
): Promise<DeviceChannel> {
  const { data } = await api.patch<DeviceChannel>(`${BASE}/channels/${id}/`, payload);
  return data;
}

export async function deleteChannel(id: number): Promise<void> {
  await api.delete(`${BASE}/channels/${id}/`);
}

// Appliances
export async function fetchAppliances(): Promise<Appliance[]> {
  const { data } = await api.get<Appliance[] | { results?: Appliance[] }>(
    `${BASE}/appliances/`
  );
  return unwrapList(data);
}

export async function createAppliance(
  payload: CreateAppliancePayload
): Promise<Appliance> {
  const { data } = await api.post<Appliance>(`${BASE}/appliances/`, payload);
  return data;
}

export async function updateAppliance(
  id: number,
  payload: UpdateAppliancePayload
): Promise<Appliance> {
  const { data } = await api.patch<Appliance>(`${BASE}/appliances/${id}/`, payload);
  return data;
}

export async function deleteAppliance(id: number): Promise<void> {
  await api.delete(`${BASE}/appliances/${id}/`);
}

// Live State & Sensor Readings
export async function fetchLiveStates(): Promise<ChannelLiveState[]> {
  const { data } = await api.get<
    ChannelLiveState[] | { results?: ChannelLiveState[] }
  >(`${BASE}/live-state/`);
  return unwrapList(data);
}

export async function fetchDeviceLiveStates(): Promise<DeviceLiveState[]> {
  const { data } = await api.get<
    DeviceLiveState[] | { results?: DeviceLiveState[] }
  >(`${BASE}/device-live-state/`);
  return unwrapList(data);
}

export async function fetchSensorReadings(): Promise<SensorReading[]> {
  const { data } = await api.get<SensorReading[] | { results?: SensorReading[] }>(
    `${BASE}/readings/`
  );
  return unwrapList(data);
}

// Appliance Thresholds
export async function fetchThresholds(): Promise<ApplianceThreshold[]> {
  const { data } = await api.get<
    ApplianceThreshold[] | { results?: ApplianceThreshold[] }
  >(`${BASE}/thresholds/`);
  return unwrapList(data);
}

export async function createThreshold(
  payload: UpsertThresholdPayload
): Promise<ApplianceThreshold> {
  const { data } = await api.post<ApplianceThreshold>(`${BASE}/thresholds/`, payload);
  return data;
}

export async function updateThreshold(
  id: number,
  payload: Partial<UpsertThresholdPayload>
): Promise<ApplianceThreshold> {
  const { data } = await api.patch<ApplianceThreshold>(
    `${BASE}/thresholds/${id}/`,
    payload
  );
  return data;
}

// Faults & Alerts
export async function fetchFaults(): Promise<FaultEvent[]> {
  const { data } = await api.get<FaultEvent[] | { results?: FaultEvent[] }>(
    `${BASE}/faults/`
  );
  return unwrapList(data);
}

export async function fetchAlerts(): Promise<AlertItem[]> {
  const { data } = await api.get<AlertItem[] | { results?: AlertItem[] }>(
    `${BASE}/alerts/`
  );
  return unwrapList(data);
}

export async function markAlertRead(id: number, isRead = true): Promise<AlertItem> {
  const { data } = await api.patch<AlertItem>(`${BASE}/alerts/${id}/`, {
    is_read: isRead,
  });
  return data;
}

// Device Commands
export async function fetchCommands(): Promise<DeviceCommand[]> {
  const { data } = await api.get<DeviceCommand[] | { results?: DeviceCommand[] }>(
    `${BASE}/commands/`
  );
  return unwrapList(data);
}

export async function createDeviceCommand(
  payload: CreateCommandPayload
): Promise<DeviceCommand> {
  const { data } = await api.post<DeviceCommand>(`${BASE}/commands/`, payload);
  return data;
}

// Energy Summaries
export async function fetchDailyEnergySummaries(): Promise<DailyEnergySummary[]> {
  const { data } = await api.get<
    DailyEnergySummary[] | { results?: DailyEnergySummary[] }
  >(`${BASE}/daily-energy/`);
  return unwrapList(data);
}

export async function fetchMonthlyEnergySummaries(): Promise<MonthlyEnergySummary[]> {
  const { data } = await api.get<
    MonthlyEnergySummary[] | { results?: MonthlyEnergySummary[] }
  >(`${BASE}/monthly-energy/`);
  return unwrapList(data);
}
