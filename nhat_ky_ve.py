"""Hợp nhất nhật ký giao dịch vé từ hai máy chủ FUTA."""


def merge_logs(log_a, log_b):
    """Trộn hai nhật ký đã xếp theo thời điểm; cùng thời điểm thì bản ghi máy chủ A trước; bỏ bản ghi trùng mã giao dịch. Trả (list mới, số bản bỏ)."""
    merged = []
    seen_tx_ids = set()
    dropped = 0
    i = 0
    j = 0
    len_a = len(log_a)
    len_b = len(log_b)

    while i < len_a and j < len_b:
        # Dùng <= để khi cùng thời điểm (log_a[i][0] == log_b[j][0]), bản ghi máy chủ A được chọn trước.
        if log_a[i][0] <= log_b[j][0]:
            record = log_a[i]
            i += 1
        else:
            record = log_b[j]
            j += 1

        # Kiểm tra mã giao dịch trong set: nếu đã gặp thì bỏ và tăng bộ đếm trùng.
        tx_id = record[1]
        if tx_id in seen_tx_ids:
            dropped += 1
        else:
            seen_tx_ids.add(tx_id)
            merged.append(record)

    # Xử lý phần còn lại của máy chủ A (vẫn phải qua bước bỏ trùng).
    while i < len_a:
        record = log_a[i]
        i += 1
        tx_id = record[1]
        if tx_id in seen_tx_ids:
            dropped += 1
        else:
            seen_tx_ids.add(tx_id)
            merged.append(record)

    # Xử lý phần còn lại của máy chủ B (vẫn phải qua bước bỏ trùng).
    while j < len_b:
        record = log_b[j]
        j += 1
        tx_id = record[1]
        if tx_id in seen_tx_ids:
            dropped += 1
        else:
            seen_tx_ids.add(tx_id)
            merged.append(record)

    return merged, dropped


def valid_tickets(log):
    """Duyệt nhật ký đã hợp nhất; trả (list mã vé còn hiệu lực theo thứ tự bán, list cảnh báo)."""
    # Dùng dict để vừa tra cứu/xóa O(1), vừa giữ nguyên thứ tự bán (Python 3.7+).
    active_tickets = {}
    warnings = []

    for timestamp, tx_id, tx_type, ticket_id in log:
        if tx_type == "bán":
            if ticket_id in active_tickets:
                warnings.append(f"{timestamp} {tx_id}: vé {ticket_id} đã bán")
            else:
                active_tickets[ticket_id] = True
        elif tx_type == "hủy":
            if ticket_id not in active_tickets:
                warnings.append(f"{timestamp} {tx_id}: hủy vé {ticket_id} chưa bán")
            else:
                del active_tickets[ticket_id]
        else:
            warnings.append(f"{timestamp} {tx_id}: loại giao dịch lạ {tx_type}")

    return list(active_tickets.keys()), warnings


def report(log_a, log_b):
    """Các dòng báo cáo cuối ngày."""
    merged, dropped = merge_logs(log_a, log_b)
    active, warnings = valid_tickets(merged)
    lines = [
        f"Giao dịch: {len(merged)} | Bỏ trùng: {dropped} | Vé còn hiệu lực: {len(active)}"
    ]
    for warning in warnings:
        lines.append(f"Cảnh báo {warning}")
    return lines


if __name__ == "__main__":
    log_a = [("07:00:05", "G01", "bán", "V101"), ("07:00:09", "G02", "bán", "V102"),
             ("07:02:00", "G04", "hủy", "V101"), ("07:05:30", "G06", "hủy", "V109")]
    log_b = [("07:00:05", "G01", "bán", "V101"), ("07:00:09", "G03", "bán", "V103"),
             ("07:02:00", "G04", "hủy", "V101"), ("07:03:10", "G05", "bán", "V102"), ("07:07:00", "G07", "đổi", "V103")]
    merged, dropped = merge_logs(log_a, log_b)
    print("Thứ tự:", ", ".join(r[1] for r in merged), "| bỏ", dropped)
    print("\n".join(report(log_a, log_b)))
    print(report([], []))
