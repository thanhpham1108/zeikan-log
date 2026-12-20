import type { S } from './api'
export const statusNames: Record<S['JobInfo']['status'], string> = {
  DRAFT: 'Bản nháp',
  PROCESSING: 'Đang xử lý',
  REVIEW: 'Cần kiểm tra',
  COMPLETED: 'Hoàn tất',
}
export const taskNames: Record<S['FileInfo']['state'], string> = {
  QUEUED: 'Đang chờ',
  PROCESSING: 'Đang đọc',
  READY: 'Đã đọc',
  FAILED: 'Lỗi đọc',
}
export const issueNames: Record<string, string> = {
  MATCH: 'Khớp',
  REVIEW: 'Cần xem lại',
  MISMATCH: 'Sai lệch',
  MISSING: 'Còn thiếu',
}
export const docNames: Record<string, string> = {
  INVOICE: 'Hóa đơn',
  PACKING_LIST: 'Phiếu đóng gói',
  BOOKING: 'Xác nhận đặt chỗ',
  BILL_OF_LADING: 'Vận đơn',
  ARRIVAL_NOTICE: 'Thông báo hàng đến',
  EDO: 'Lệnh giao hàng',
  SI: 'Chỉ dẫn vận chuyển',
  VGM: 'Xác nhận khối lượng',
  CUSTOMS_DECLARATION: 'Chứng từ hải quan',
  ISF: 'Khai báo an ninh',
  CONTAINER_DETAIL: 'Thông tin container',
  WEIGHT_TICKET: 'Phiếu cân',
  WAREHOUSE_RELEASE: 'Phiếu xuất kho',
  PURCHASE_ORDER: 'Đơn đặt hàng',
  ITEM_MASTER: 'Danh mục hàng',
  EMAIL: 'Nội dung thư',
  BOM: 'Định mức vật tư',
  OTHER: 'Tài liệu khác',
  UNKNOWN: 'Chưa phân loại',
}
export const labels: Record<string, string> = {
  as_of: 'Ngày khai',
  customs_office: 'Cơ quan hải quan',
  processing_unit: 'Bộ phận xử lý',
  broker_code: 'Mã đại lý',
  exporter: 'Người xuất khẩu',
  exporter_address: 'Địa chỉ bên xuất',
  exporter_code: 'Mã bên xuất',
  exporter_country: 'Nước bên xuất',
  importer: 'Người nhập khẩu',
  importer_address: 'Địa chỉ bên nhập',
  importer_code: 'Mã bên nhập',
  importer_country: 'Nước bên nhập',
  invoice_kind: 'Loại hóa đơn',
  invoice_number: 'Số hóa đơn',
  invoice_date: 'Ngày hóa đơn',
  incoterm: 'Điều kiện giao hàng',
  payment_method: 'Phương thức thanh toán',
  currency: 'Đồng tiền',
  total_amount: 'Tổng trị giá',
  country_of_origin: 'Xuất xứ',
  booking_number: 'Số đặt chỗ',
  bill_kind: 'Loại vận đơn',
  bl_number: 'Số vận đơn',
  shipper: 'Người gửi hàng',
  consignee: 'Người nhận hàng',
  vessel: 'Tên tàu',
  voyage: 'Số chuyến',
  port_of_loading: 'Cảng xếp hàng',
  port_of_discharge: 'Cảng dỡ hàng',
  final_place: 'Điểm đến cuối',
  warehouse_code: 'Mã kho',
  eta: 'Ngày đến dự kiến',
  etd: 'Ngày đi dự kiến',
  total_packages: 'Số kiện',
  package_unit: 'Đơn vị kiện',
  weight_unit: 'Đơn vị trọng lượng',
  gross_weight: 'Trọng lượng cả bì',
  net_weight: 'Trọng lượng tịnh',
  container_number: 'Số container',
  container_required: 'Có sử dụng container?',
  permit_required: 'Cần giấy phép?',
  permit_reference: 'Số giấy phép',
  origin_proof_required: 'Cần chứng nhận xuất xứ?',
  origin_proof: 'Chứng từ xuất xứ',
  item_number: 'Mã hàng',
  description: 'Mô tả hàng hóa',
  attributes: 'Đặc tính hàng hóa',
  quantity: 'Số lượng',
  unit: 'Đơn vị',
  quantity2: 'Số lượng thứ hai',
  unit2: 'Đơn vị thứ hai',
  unit_price: 'Đơn giá',
  price_basis: 'Hệ số giá',
  amount: 'Thành tiền',
  hs_code: 'Mã HS',
  verified_gross_mass: 'Khối lượng đã xác nhận',
  product_code: 'Mã thành phẩm',
  material_code: 'Mã nguyên liệu',
  consumption_norm: 'Định mức',
  material_weight: 'Khối lượng vật tư',
  material_description: 'Tên vật tư',
  material_unit: 'Đơn vị vật tư',
  process_loss: 'Tiêu hao',
  loss_rate: 'Tỷ lệ hao hụt',
  notify_party: 'Bên nhận thông báo',
  invoice_id: 'Hóa đơn sử dụng',
  lines: 'Danh sách hàng',
  packing: 'Dòng đóng gói',
  unmatched: 'Dòng chưa ghép',
  reused: 'Dòng ghép lặp',
}
export const groups: [string, (keyof S['Header-Output'])[]][] = [
  ['Thông tin khai báo', ['as_of', 'customs_office', 'processing_unit', 'broker_code']],
  [
    'Các bên giao dịch',
    [
      'exporter',
      'exporter_code',
      'exporter_address',
      'exporter_country',
      'importer',
      'importer_code',
      'importer_address',
      'importer_country',
    ],
  ],
  [
    'Hóa đơn và trị giá',
    [
      'invoice_number',
      'invoice_date',
      'invoice_kind',
      'incoterm',
      'currency',
      'total_amount',
      'payment_method',
      'country_of_origin',
    ],
  ],
  [
    'Vận chuyển đường biển',
    [
      'bl_number',
      'bill_kind',
      'booking_number',
      'vessel',
      'voyage',
      'shipper',
      'consignee',
      'port_of_loading',
      'port_of_discharge',
      'final_place',
      'eta',
      'etd',
      'warehouse_code',
    ],
  ],
  [
    'Đóng gói và chứng từ bổ sung',
    [
      'total_packages',
      'package_unit',
      'gross_weight',
      'net_weight',
      'weight_unit',
      'container_required',
      'container_number',
      'permit_required',
      'permit_reference',
      'origin_proof_required',
      'origin_proof',
    ],
  ],
]
export const lineFields: (keyof S['Item'])[] = [
  'item_number',
  'description',
  'attributes',
  'country_of_origin',
  'quantity',
  'unit',
  'unit_price',
  'amount',
  'price_basis',
  'quantity2',
  'unit2',
  'gross_weight',
  'net_weight',
  'weight_unit',
]
export const dates = ['as_of', 'eta', 'etd', 'invoice_date']
export const numeric = [
  'total_amount',
  'total_packages',
  'gross_weight',
  'net_weight',
  'quantity',
  'quantity2',
  'unit_price',
  'price_basis',
  'amount',
]
export const eventNames: Record<string, string> = {
  'files.received': 'Đã nhận tệp',
  'file.retry': 'Đọc lại tệp',
  'file.review': 'Cập nhật trạng thái tệp',
  'document.classified': 'Rà soát loại chứng từ',
  'extraction.ready': 'Đã trích xuất',
  'extraction.retry': 'Thử đọc lại',
  'extraction.failed': 'Đọc tệp thất bại',
  'invoice.selected': 'Chọn hóa đơn',
  'header.changed': 'Sửa thông tin chung',
  'line.created': 'Thêm dòng',
  'line.changed': 'Sửa dòng',
  'line.removed': 'Loại dòng',
  'hs.confirmed': 'Xác nhận HS',
  'issue.resolved': 'Giải trình chênh lệch',
  'draft.completed': 'Hoàn tất bản nháp',
  'draft.reopened': 'Mở lại tờ khai',
}
// Keep identifiers verbatim. PostgreSQL NUMERIC values arrive as strings, sometimes in
// exponent notation. Move the decimal point as text to preserve all 30 significant digits.
export function formValue(key: string, v: unknown): string {
  const raw = String(v ?? '')
  if (!numeric.includes(key)) return raw
  const match = /^([+-]?)(\d+)(?:\.(\d+))?(?:[Ee]([+-]?\d{1,3}))?$/.exec(raw)
  if (!match) return raw
  const [, sign, whole, fraction = '', exponent = '0'] = match
  const digits = whole + fraction
  const point = whole.length + Number(exponent)
  const left = (point <= 0 ? '0' : digits.slice(0, point).padEnd(point, '0')).replace(/^0+(?=\d)/, '')
  const right = (point < 0 ? '0'.repeat(-point) + digits : digits.slice(point)).replace(/0+$/, '')
  const prefix = sign === '-' && (left !== '0' || right) ? '-' : ''
  return prefix + left + (right ? '.' + right : '')
}
export function value(v: unknown, key = ''): string {
  if (v == null || v === '') return '—'
  if (typeof v === 'boolean') return v ? 'Có' : 'Không'
  return formValue(key, v)
}
export function shortDate(v: string) {
  return new Intl.DateTimeFormat('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
  }).format(new Date(v))
}
export function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null
}
export function obs(v: unknown): string {
  return isRecord(v) ? value(v.value) : '—'
}
export function required(rules: S['ProfilesOut'], job: S['JobInfo'], form: Record<string, unknown>) {
  const keys = new Set(rules.required_header[job.direction])
  for (const [condition, field] of Object.entries(rules.conditions)) {
    if (condition.endsWith('_required')) keys.add(condition)
    if (
      form[condition] === true ||
      form[condition] === 'true' ||
      (condition === 'bl_number' && form[condition])
    )
      keys.add(field)
  }
  return keys
}
