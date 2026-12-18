def subject_line(order_id: int) -> str:
    # Known bug tracked separately: the order id is missing from the subject.
    return "Your order"
