"""FAQ knowledge base for Switchboard, a fictional appointment-booking and
customer-support business. Used to seed the knowledge_base MCP server's
ChromaDB collection.
"""

FAQ_DOCS: list[dict[str, str]] = [
    {
        "id": "hours",
        "question": "What are your business hours?",
        "answer": "We're open Monday through Friday, 9 AM to 5 PM. We're closed on weekends and major holidays.",
    },
    {
        "id": "refund-policy",
        "question": "What is your refund policy?",
        "answer": "Refunds are available within 30 days of purchase if you're not satisfied. Contact support with your order number to start a refund.",
    },
    {
        "id": "cancellation-policy",
        "question": "What is your appointment cancellation policy?",
        "answer": "You can cancel or reschedule an appointment free of charge up to 24 hours before the scheduled time. Cancellations within 24 hours may incur a small fee.",
    },
    {
        "id": "how-to-book",
        "question": "How do I book an appointment?",
        "answer": "Just tell us the date and type of appointment you'd like, and we'll check availability and book it for you on the spot.",
    },
    {
        "id": "reschedule",
        "question": "How do I reschedule an existing appointment?",
        "answer": "Tell us your name and the new date you'd like, and we'll check availability and move your appointment for you.",
    },
    {
        "id": "pricing",
        "question": "How much do your services cost?",
        "answer": "Pricing depends on the service. Standard consultations start at $50, and extended sessions start at $120. We'll confirm exact pricing when booking.",
    },
    {
        "id": "payment-methods",
        "question": "What payment methods do you accept?",
        "answer": "We accept all major credit cards, debit cards, and digital wallets like Apple Pay and Google Pay. We do not accept cash for phone bookings.",
    },
    {
        "id": "late-policy",
        "question": "What happens if I'm late to my appointment?",
        "answer": "We hold your slot for 15 minutes past the scheduled time. After that, it may be given up and you'll need to rebook.",
    },
    {
        "id": "location",
        "question": "Where are you located?",
        "answer": "Our main office is at 123 Market Street, Suite 400. We also offer remote/phone appointments for many services.",
    },
    {
        "id": "remote-appointments",
        "question": "Do you offer remote or phone appointments?",
        "answer": "Yes, most of our services are available remotely by phone or video call in addition to in-person visits.",
    },
    {
        "id": "account-status",
        "question": "How do I check my account status?",
        "answer": "Give us your name or customer ID and we can look up your account status, balance, and recent activity.",
    },
    {
        "id": "update-contact-info",
        "question": "How do I update my contact information?",
        "answer": "Let us know your name or customer ID and the new phone number or email, and we'll update your account.",
    },
    {
        "id": "membership",
        "question": "Do you offer memberships or subscriptions?",
        "answer": "Yes, we offer a monthly membership that includes two free consultations and 10% off additional services.",
    },
    {
        "id": "cancel-membership",
        "question": "How do I cancel my membership?",
        "answer": "Memberships can be canceled any time with no penalty. The cancellation takes effect at the end of the current billing cycle.",
    },
    {
        "id": "data-privacy",
        "question": "How do you handle my personal data?",
        "answer": "We only use your information to manage appointments and your account. We never sell customer data to third parties.",
    },
    {
        "id": "group-bookings",
        "question": "Can I book an appointment for a group?",
        "answer": "Yes, group bookings of up to 6 people are supported. Let us know the group size when booking so we can allocate enough time.",
    },
    {
        "id": "holidays",
        "question": "Are you open on holidays?",
        "answer": "We're closed on all major public holidays. Check with us directly if you're unsure about a specific date.",
    },
    {
        "id": "emergency-contact",
        "question": "What if I have an urgent issue outside business hours?",
        "answer": "For urgent issues outside business hours, please email urgent@switchboard.example and we'll respond as soon as we reopen.",
    },
    {
        "id": "first-visit",
        "question": "What should I bring to my first appointment?",
        "answer": "Please bring a photo ID and any relevant paperwork. If you're an existing customer, your customer ID speeds things up.",
    },
    {
        "id": "satisfaction-guarantee",
        "question": "Do you offer a satisfaction guarantee?",
        "answer": "Yes, if you're not satisfied with a service, let us know within 7 days and we'll make it right or issue a refund.",
    },
]
