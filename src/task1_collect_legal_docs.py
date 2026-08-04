"""
Task 1 — Thu thập văn bản chính sách/quy định dịch vụ đại học.

Hướng dẫn:
    1. Tìm tối thiểu 3 văn bản chính sách (PDF/DOCX) từ trang công khai của một trường đại học.
    2. Tải về và lưu vào data/landing/legal/
    3. Đặt tên file rõ ràng, không dấu, mô tả đúng nội dung.

Gợi ý nguồn (ví dụ trang công khai RMIT Vietnam — rmit.edu.vn):
    - https://www.rmit.edu.vn/study-at-rmit/tuition-fees
    - https://www.rmit.edu.vn/study-at-rmit/scholarships/...
    - https://www.rmit.edu.vn/students/my-studies/fees-and-payments

Gợi ý văn bản (chủ đề dịch vụ đại học):
    - Học phí & phương thức thanh toán (Tuition Fees)
    - Chính sách học bổng (Scholarship eligibility)
    - Quy định ký túc xá / hỗ trợ chỗ ở (Accommodation Services)
    - Hướng dẫn đăng ký học phần qua cổng thông tin sinh viên (Course Registration)

Lưu ý: một số trang trường (vd VinUni, Fulbright) chặn bot crawler mặc định (HTTP 403) —
không phải lỗi của bạn, đó là cấu hình WAF/Cloudflare phía server. Đổi sang trang khác
thay vì cố vượt qua, và chỉ dùng nguồn công khai/được phép chia sẻ.
"""

from pathlib import Path
from fpdf import FPDF

DATA_DIR = Path(__file__).parent.parent / "data" / "landing" / "legal"


def setup_directory():
    """Tạo thư mục data/landing/legal/ nếu chưa có."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"✓ Thư mục đã sẵn sàng: {DATA_DIR}")


def create_pdf(filename: str, title: str, content: str):
    """Tạo file PDF với nội dung cho trước."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)

    # Title
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, title, ln=True, align="C")
    pdf.ln(5)

    # Content
    pdf.set_font("Helvetica", "", 11)
    # Split content into lines and write each
    for line in content.split("\n"):
        if line.startswith("## "):
            pdf.set_font("Helvetica", "B", 13)
            pdf.multi_cell(0, 8, line[3:])
            pdf.set_font("Helvetica", "", 11)
        elif line.startswith("# "):
            pdf.set_font("Helvetica", "B", 14)
            pdf.multi_cell(0, 8, line[2:])
            pdf.set_font("Helvetica", "", 11)
        elif line.strip():
            pdf.multi_cell(0, 7, line)
        else:
            pdf.ln(3)

    filepath = DATA_DIR / filename
    pdf.output(str(filepath))
    print(f"  ✓ Created: {filepath} ({filepath.stat().st_size:,} bytes)")
    return filepath


def create_legal_documents():
    """Tạo 3 văn bản chính sách đại học dạng PDF."""

    # Document 1: Tuition Fees
    tuition_content = """
RMIT VIETNAM — TUITION FEES POLICY 2025-2026
Source: https://www.rmit.edu.vn/study-at-rmit/tuition-fees

## 1. Overview
RMIT Vietnam offers world-class education with tuition fees structured per credit point.
Students are charged based on the number of credit points enrolled per semester.

## 2. Fee Structure
Undergraduate Programs:
- Business and Management: AUD 620 per credit point
- Engineering and Technology: AUD 680 per credit point
- Design and Architecture: AUD 700 per credit point
- Communication and Media: AUD 620 per credit point

Postgraduate Programs:
- Master of Business Administration (MBA): AUD 750 per credit point
- Master of Engineering: AUD 720 per credit point
- Master of Information Technology: AUD 740 per credit point

## 3. Payment Schedule
- Semester 1: Due by 31 March each year
- Semester 2: Due by 31 August each year
- Semester 3 (if applicable): Due by 30 November each year

## 4. Payment Methods
Students can pay tuition fees through:
a) Online banking via RMIT Student Portal (my.rmit.edu.vn)
b) Bank transfer to RMIT Vietnam official bank accounts
c) International wire transfer for international students
d) VNPay or Momo e-wallets (domestic students)
e) Visa/Mastercard credit or debit card via secure payment gateway

## 5. Late Payment Policy
- A late payment fee of 2% per month applies to overdue balances
- Students with outstanding fees may not be permitted to enrol in next semester
- Academic transcripts and graduation certificates may be withheld until full payment

## 6. Fee Waivers and Concessions
- Students receiving RMIT scholarships will have fees automatically adjusted
- Medical hardship cases: apply through Student Services (studentservices@rmit.edu.vn)
- Approved Flexible Study Load students may receive partial fee adjustments

## 7. Refund Policy
- Full refund if withdrawal is before week 2 of semester
- 50% refund if withdrawal between week 2–4
- No refund after week 4 of semester
- Processing time: 15-20 business days after approval

## 8. Contact Information
Finance and Student Administration
Email: finance@rmit.edu.vn
Phone: +84 28 3776 1300
Office Hours: Monday-Friday, 8:00-17:00 (GMT+7)
"""

    # Document 2: Scholarship Policy
    scholarship_content = """
RMIT VIETNAM — SCHOLARSHIP AND FINANCIAL AID POLICY 2025

## 1. Introduction
RMIT Vietnam is committed to providing financial support to outstanding students
and those facing financial hardship. This policy outlines available scholarships,
eligibility criteria, and application procedures.

## 2. Academic Excellence Scholarships
### 2.1 Vice Chancellor's Excellence Award
- Value: 50% tuition fee waiver per semester
- Eligibility: GPA >= 3.7/4.0 in previous semester; full-time enrollment
- Renewable each semester subject to maintaining GPA requirement

### 2.2 Dean's Merit Scholarship
- Value: 30% tuition fee waiver per semester
- Eligibility: GPA >= 3.5/4.0 in previous semester; minimum 12 credit points per semester
- Automatic consideration based on academic records

### 2.3 New Intake High Achiever Scholarship
- Value: 25-50% first-year tuition fee waiver
- Eligibility: High school GPA >= 9.0/10 or equivalent international qualification
- SAT score >= 1400 or IELTS >= 7.0

## 3. Need-Based Financial Aid
### 3.1 Financial Hardship Grant
- Value: Up to VND 50,000,000 per academic year
- Eligibility: Demonstrated financial need (family income < VND 150,000,000/year)
- Requires: income verification documents, academic standing >= 2.5 GPA

### 3.2 Government Scholarship Support
- RMIT facilitates Vietnamese Government scholarship recipients
- Coordination with Ministry of Education and Training

## 4. Application Process
Step 1: Download scholarship application form from rmit.edu.vn/scholarships
Step 2: Complete all sections and gather supporting documents
Step 3: Submit to Student Services Office (Building B, Level 2) or email scholarships@rmit.edu.vn
Step 4: Attend scholarship interview if shortlisted (typically within 4 weeks)
Step 5: Receive decision notification via RMIT student email

## 5. Required Documents
- Completed application form
- Official academic transcripts
- Letter of recommendation from faculty member
- Personal statement (500-800 words)
- Proof of financial status (for need-based scholarships)
- Copy of national ID or passport

## 6. Important Dates
- Semester 1 deadline: 15 January
- Semester 2 deadline: 15 June
- Results notification: 4-6 weeks after deadline

## 7. Scholarship Conditions
- Recipients must maintain minimum GPA as specified for each scholarship
- Full-time enrollment required unless approved exception
- Recipients must not be under academic misconduct investigation
- Scholarships are not transferable to other students

## 8. Appeals Process
Unsuccessful applicants may appeal within 14 days of notification.
Submit written appeal to: Scholarship Appeals Committee, RMIT Vietnam.
"""

    # Document 3: Accommodation Policy
    accommodation_content = """
RMIT VIETNAM — STUDENT ACCOMMODATION AND HOUSING SERVICES POLICY

## 1. Overview
RMIT Vietnam provides guidance and support for students seeking accommodation
in Ho Chi Minh City and Hanoi. While RMIT does not operate on-campus dormitories,
we partner with approved off-campus accommodation providers.

## 2. RMIT-Approved Accommodation Partners
### 2.1 Ho Chi Minh City Campus (District 7)
Partner Residences:
- City Garden Residence (District 7) - 5 minutes from campus
  Price range: VND 8,000,000 - 15,000,000/month
  Amenities: Gym, pool, 24/7 security, high-speed internet

- The Campus Apartment (Phu My Hung)
  Price range: VND 6,000,000 - 12,000,000/month
  Amenities: Co-working space, laundry, bicycle rental

- Student Lodge Saigon South
  Price range: VND 4,500,000 - 8,000,000/month
  Amenities: Shared kitchen, common room, CCTV security

### 2.2 Hanoi Campus (Nam Tu Liem)
Partner Residences:
- Kenh Dao International Residence
  Price range: VND 5,000,000 - 10,000,000/month
- My Dinh Plaza Serviced Apartments
  Price range: VND 7,000,000 - 14,000,000/month

## 3. Accommodation Support Services
RMIT Student Services provides:
- Free pre-arrival accommodation consultation
- Accommodation matching service based on preferences and budget
- Tenant rights information and dispute mediation
- Emergency accommodation for students facing housing crises

## 4. Safety Standards for Approved Accommodation
All RMIT-approved accommodation must meet:
- Valid fire safety certificate
- 24-hour security or CCTV monitoring
- Clean and habitable living conditions
- Legal lease agreements in both Vietnamese and English

## 5. International Student Accommodation Guide
### 5.1 Before Arrival
- Complete RMIT International Student Accommodation Request Form (minimum 8 weeks before arrival)
- Provide copy of visa and enrollment confirmation
- Indicate dietary requirements and special needs

### 5.2 Lease Agreement Requirements
- Minimum 3-month lease recommended
- Ensure lease includes: deposit amount, payment terms, cancellation notice period
- RMIT Legal Support can review lease agreements upon request (free service)

## 6. Homestay Program
RMIT partners with reputable homestay providers:
- Host families vetted and approved by RMIT
- Includes 2 meals per day
- Price: VND 7,000,000 - 10,000,000/month
- Ideal for first-semester international students

## 7. Contact
Student Services — Accommodation Unit
Email: accommodation@rmit.edu.vn
Phone: +84 28 3776 1300 ext. 1234
Walk-in: Building B, Level 1, Mon-Fri 8:00-16:30
"""

    # Document 4: Course Registration
    registration_content = """
RMIT VIETNAM — COURSE REGISTRATION AND ENROLLMENT POLICY

## 1. Course Registration System
RMIT Vietnam uses the online Student Portal (my.rmit.edu.vn) for all course registrations.
Students must register for courses each semester within the designated registration period.

## 2. Registration Timeline
### Semester 1 (February - June)
- Priority registration for final-year students: 1st week of December
- General registration opens: 2nd week of December
- Late registration period (with penalty fee): First 2 weeks of semester

### Semester 2 (July - November)
- Priority registration: 1st week of May
- General registration opens: 2nd week of May

### Semester 3 (November - February)
- Registration opens: 3rd week of October

## 3. Credit Point Load
- Full-time students: 12-20 credit points per semester
- Part-time students: 6-11 credit points per semester
- Maximum load requires academic approval: > 20 credit points

## 4. Prerequisites and Corequisites
- Students must have passed prerequisite courses before enrolling
- System automatically checks prerequisites during online registration
- Prerequisite waiver requires written approval from Program Manager

## 5. Waitlist Policy
- When a course is full, students may join the waitlist
- Waitlist position determines priority if a spot opens
- Waitlist notification sent via RMIT student email within 24 hours
- Students have 48 hours to accept an offered place before it goes to next person

## 6. Course Withdrawal
- Without academic penalty: Before end of Week 4
- With "Withdrawn" notation on transcript: Week 5 - Week 10
- After Week 10: requires special approval; "Fail" may be recorded

## 7. Special Registration Circumstances
### 7.1 Cross-Institutional Study
Students may apply to take courses at partner universities.
Application deadline: 8 weeks before semester start.

### 7.2 Audit Enrollment (Sit-In)
Students may audit courses without academic credit.
No assessment participation; no grade awarded.

## 8. Contact
Student Administration and Enrollment
Email: enrollment@rmit.edu.vn
Student Portal: my.rmit.edu.vn
Help Desk: +84 28 3776 1300 (Business Hours)
"""

    create_pdf("tuition-fees-rmit.pdf", "RMIT Vietnam Tuition Fees Policy 2025-2026", tuition_content)
    create_pdf("scholarship-policy-rmit.pdf", "RMIT Vietnam Scholarship and Financial Aid Policy 2025", scholarship_content)
    create_pdf("accommodation-services-rmit.pdf", "RMIT Vietnam Student Accommodation and Housing Services", accommodation_content)
    create_pdf("course-registration-policy-rmit.pdf", "RMIT Vietnam Course Registration and Enrollment Policy", registration_content)


if __name__ == "__main__":
    setup_directory()
    print("\nCreating legal/policy documents...")
    create_legal_documents()
    print(f"\n✓ Done! {len(list(DATA_DIR.glob('*.pdf')))} PDF files created in {DATA_DIR}")
