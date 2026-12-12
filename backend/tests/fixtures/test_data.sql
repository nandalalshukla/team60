-- Small, fixed test data in the data guide's format (IDs, enums, slot values).
-- Enough rows for every SRS 12.1 test message; the real mock data is seeded by
-- the data team's seed.py. Tests assert on these exact names, so keep them stable.

INSERT INTO departments (id, code, name, building) VALUES
  ('dept_comp', 'comp', 'Computer Engineering', 'Block E1'),
  ('dept_mech', 'mech', 'Mechanical Engineering', 'Block E2'),
  ('dept_extc', 'extc', 'Electronics and Telecommunication', 'Block E3'),
  ('dept_comm', 'comm', 'Commerce', 'Block H1'),
  ('dept_arts', 'arts', 'Arts', 'Block H2');

INSERT INTO contacts (id, name, role, department, dept_code, domain, phone, email, office_location, hours, what_to_bring, is_emergency) VALUES
  ('c_gen_helpdesk', 'Ms. Kavya Nair', 'Helpdesk', 'Student Services', NULL, 'general', '+91 20 4000 1000', 'helpdesk@example.edu', 'Admin Building, Ground Floor', 'Mon to Sat, 9 am to 6 pm', 'Your ID card', false),
  ('c_emg_ambulance', 'Campus Ambulance', 'Emergency Ambulance', 'Campus Health Centre', NULL, 'emergency', '+91 20 4000 1999', NULL, 'Health Centre gate', '24x7', NULL, true),
  ('c_emg_security', 'Campus Security', 'Security Control Room', 'Estate Office', NULL, 'emergency', '+91 20 4000 1998', NULL, 'Main Gate', '24x7', NULL, true),
  ('c_hlt_medical_officer', 'Dr. Meera Kulkarni', 'Medical Officer', 'Campus Health Centre', NULL, 'health', '+91 20 4000 1101', 'health@example.edu', 'Health Centre, Ground Floor', 'Mon to Sat, 9 am to 5 pm', 'Your ID card and any old prescriptions', false),
  ('c_hlt_reception', 'Health Centre Reception', 'Medical Certificates', 'Campus Health Centre', NULL, 'health', '+91 20 4000 1102', NULL, 'Health Centre, Ground Floor', 'Mon to Sat, 9 am to 5 pm', 'Doctor''s note and your ID card', false),
  ('c_hlt_tieup_hospital', 'Dr. Vikram Shah', 'Orthopaedic Surgeon', 'City Care Hospital (tie-up)', NULL, 'health', '+91 20 4000 1150', NULL, 'City Care Hospital, 2 km', '24x7 emergency', 'Your student ID for the discount', false),
  ('c_mw_senior_counsellor', 'Ms. Ananya Rao', 'Senior Counsellor', 'Student Counselling Centre', NULL, 'mental_wellbeing', '+91 20 4000 1201', 'counselling@example.edu', 'Library Building, 2nd Floor', 'Mon to Fri, 10 am to 6 pm', 'Nothing, just come in or call', false),
  ('c_mw_counsellor_24x7', 'Northfield 24x7 Counsellor Line', 'On-call Counsellor', 'Student Counselling Centre', NULL, 'mental_wellbeing', '+91 20 4000 1299', NULL, 'Phone only', '24x7', NULL, true),
  ('c_mw_peer_buddy', 'Mr. Arjun Menon', 'Peer Buddy Coordinator', 'Student Counselling Centre', NULL, 'mental_wellbeing', '+91 20 4000 1202', NULL, 'Student Activity Centre', 'Mon to Fri, 2 pm to 6 pm', 'Nothing, just say you are new', false),
  ('c_fin_accounts_officer', 'Mr. Rajesh Iyer', 'Accounts Officer', 'Accounts Section', NULL, 'finance', '+91 20 4000 1301', 'accounts@example.edu', 'Admin Building, Room 104', 'Mon to Fri, 10 am to 5 pm', 'Fee receipt, ID card, income certificate if asking for installments', false),
  ('c_fin_fee_desk', 'Fee Desk', 'Fee Collection', 'Accounts Section', NULL, 'finance', '+91 20 4000 1302', NULL, 'Admin Building, Room 102', 'Mon to Fri, 10 am to 4 pm', 'Transaction ID, bank statement showing the deduction, ID card', false),
  ('c_fin_scholarship_cell', 'Ms. Priya Deshmukh', 'Scholarship Officer', 'Scholarship Cell', NULL, 'finance', '+91 20 4000 1303', 'scholarships@example.edu', 'Admin Building, Room 108', 'Mon to Fri, 11 am to 4 pm', 'Income certificate, last marksheet, ID card', false),
  ('c_aca_exam_cell', 'Dr. Neha Joshi', 'Controller of Examinations', 'Exam Cell', NULL, 'academics', '+91 20 4000 1401', 'exams@example.edu', 'Admin Building, Room 201', 'Mon to Fri, 10 am to 5 pm', 'Hall ticket and medical certificate if you were sick', false),
  ('c_aca_dean_academics', 'Dr. Arvind Kulkarni', 'Dean of Academics', 'Office of the Dean', NULL, 'academics', '+91 20 4000 1402', NULL, 'Admin Building, Room 301', 'Mon to Fri, 3 pm to 5 pm', 'What you already tried and with whom', false),
  ('c_aca_dsw', 'Dr. Farah Siddiqui', 'Dean of Student Welfare', 'Student Welfare Office', NULL, 'academics', '+91 20 4000 1403', NULL, 'Admin Building, Room 305', 'Mon to Fri, 10 am to 5 pm', 'Nothing needed; your identity is protected', false),
  ('c_aca_grievance', 'Grievance Redressal Cell', 'Grievance Committee', 'Office of the Registrar', NULL, 'academics', '+91 20 4000 1404', 'grievance@example.edu', 'Admin Building, Room 310', 'Mon to Fri, 10 am to 5 pm', 'A short written complaint with dates', false),
  ('c_aca_anti_ragging', 'Anti-Ragging Committee', 'Anti-Ragging Squad', 'Student Welfare Office', NULL, 'academics', '+91 20 4000 1405', NULL, 'Admin Building, Room 306', '24x7 phone', 'Nothing needed; you can stay anonymous', false),
  ('c_aca_hod_comp', 'Dr. Kavita Deshmukh', 'Head of Department', 'Computer Engineering', 'comp', 'academics', '+91 20 4000 1411', 'hod.comp@example.edu', 'Block E1, Room 201', 'Mon to Fri, 11 am to 1 pm', 'Subject name and dates of missed classes', false),
  ('c_aca_hod_mech', 'Dr. Sanjay Rao', 'Head of Department', 'Mechanical Engineering', 'mech', 'academics', '+91 20 4000 1412', 'hod.mech@example.edu', 'Block E2, Room 105', 'Mon to Fri, 11 am to 1 pm', 'Subject name and dates of missed classes', false),
  ('c_acc_chief_rector', 'Dr. Mohan Pillai', 'Chief Rector', 'Hostel Office', NULL, 'accommodation', '+91 20 4000 1500', NULL, 'Hostel Office, Block A', 'Mon to Sat, 10 am to 6 pm', 'Your complaint number and room number', false),
  ('c_acc_warden_c', 'Mr. Deepak More', 'Warden, Block C', 'Hostel Office', NULL, 'accommodation', '+91 20 4000 1513', NULL, 'Block C, Ground Floor', 'Daily, 8 am to 10 pm', 'Your room number', false),
  ('c_acc_warden_gh', 'Ms. Lata Shinde', 'Warden, Girls Hostel', 'Hostel Office', NULL, 'accommodation', '+91 20 4000 1515', NULL, 'Girls Hostel, Ground Floor', 'Daily, 8 am to 10 pm', 'Your room number', false),
  ('c_acc_plumbing', 'Mr. Suresh Patil', 'Plumbing Supervisor', 'Estate and Maintenance', NULL, 'accommodation', '+91 20 4000 1501', NULL, 'Maintenance Office, near Block B', 'Daily, 8 am to 8 pm', 'Your block and room number', false),
  ('c_acc_electrical', 'Mr. Ramesh Gaikwad', 'Electrical Supervisor', 'Estate and Maintenance', NULL, 'accommodation', '+91 20 4000 1502', NULL, 'Maintenance Office, near Block B', 'Daily, 8 am to 8 pm', 'Your block and room number', false);

INSERT INTO routing_rules (id, domain, sub_category, condition, contact_ids, escalation_level, priority, note) VALUES
  ('r_gen_01', 'general', 'helpdesk', '{}', '{c_gen_helpdesk}', 1, 100, 'Can point you to any office'),
  ('r_hlt_01', 'health', 'general_illness', '{}', '{c_hlt_medical_officer}', 1, 100, 'Walk in, no appointment needed'),
  ('r_hlt_02', 'health', 'general_illness', '{"severity": "worse"}', '{c_hlt_medical_officer,c_hlt_tieup_hospital}', 1, 10, 'Go today if it is getting worse'),
  ('r_hlt_03', 'health', 'injury', '{}', '{c_hlt_medical_officer}', 1, 100, NULL),
  ('r_hlt_04', 'health', 'injury', '{"can_move": "no"}', '{c_hlt_medical_officer,c_hlt_tieup_hospital}', 1, 10, 'An X-ray may be needed'),
  ('r_hlt_05', 'health', 'medical_emergency', '{}', '{c_emg_ambulance}', 1, 1, 'Call the ambulance first'),
  ('r_hlt_06', 'health', 'specialist', '{}', '{c_hlt_medical_officer}', 1, 100, 'Can refer you to a specialist'),
  ('r_hlt_07', 'health', 'medical_certificate', '{}', '{c_hlt_reception}', 1, 100, NULL),
  ('r_mw_01', 'mental_wellbeing', 'stress', '{}', '{c_mw_senior_counsellor}', 1, 100, 'Exam stress workshop on 18 December'),
  ('r_mw_02', 'mental_wellbeing', 'anxiety_low_mood', '{}', '{c_mw_senior_counsellor}', 1, 100, NULL),
  ('r_mw_03', 'mental_wellbeing', 'loneliness', '{}', '{c_mw_senior_counsellor}', 1, 100, NULL),
  ('r_mw_04', 'mental_wellbeing', 'loneliness', '{"year": "1"}', '{c_mw_peer_buddy,c_mw_senior_counsellor}', 1, 10, 'Peer buddies meet every Friday'),
  ('r_mw_05', 'mental_wellbeing', 'relationships', '{}', '{c_mw_senior_counsellor}', 1, 100, NULL),
  ('r_fin_01', 'finance', 'payment_failed', '{}', '{c_fin_fee_desk}', 1, 100, 'Deducted money usually returns in 5 to 7 days'),
  ('r_fin_02', 'finance', 'cannot_pay', '{}', '{c_fin_accounts_officer}', 1, 100, 'Ask about the installment plan'),
  ('r_fin_03', 'finance', 'scholarship', '{}', '{c_fin_scholarship_cell}', 1, 100, NULL),
  ('r_fin_04', 'finance', 'late_fee', '{}', '{c_fin_accounts_officer}', 1, 100, NULL),
  ('r_fin_05', 'finance', 'loan', '{}', '{c_fin_accounts_officer}', 1, 100, NULL),
  ('r_aca_01', 'academics', 'faculty_issue', '{"dept": "comp"}', '{c_aca_hod_comp}', 1, 10, 'Meet during office hours'),
  ('r_aca_02', 'academics', 'faculty_issue', '{"dept": "mech"}', '{c_aca_hod_mech}', 1, 10, 'Meet during office hours'),
  ('r_aca_11', 'academics', 'faculty_issue', '{}', '{c_aca_dean_academics}', 2, 10, 'If the HOD could not resolve it'),
  ('r_aca_12', 'academics', 'faculty_issue', '{}', '{c_aca_grievance}', 3, 10, 'Formal written complaint'),
  ('r_aca_13', 'academics', 'exam_issue', '{"issue": "missed_exam"}', '{c_aca_exam_cell,c_hlt_reception}', 1, 10, 'Apply within 7 days with a medical certificate'),
  ('r_aca_14', 'academics', 'ragging', '{}', '{c_aca_anti_ragging,c_aca_dsw}', 1, 1, 'Your identity is protected'),
  ('r_aca_15', 'academics', 'exam_issue', '{}', '{c_aca_exam_cell}', 1, 100, NULL),
  ('r_aca_16', 'academics', 'results_reval', '{}', '{c_aca_exam_cell}', 1, 100, NULL),
  ('r_aca_17', 'academics', 'attendance', '{"dept": "comp"}', '{c_aca_hod_comp}', 1, 10, NULL),
  ('r_acc_01', 'accommodation', 'hostel_complaint', '{"complaint_type": "electrical"}', '{c_acc_electrical}', 1, 10, 'Call with your room number'),
  ('r_acc_02', 'accommodation', 'hostel_complaint', '{"complaint_type": "water"}', '{c_acc_plumbing}', 1, 10, 'Call with your room number'),
  ('r_acc_09', 'accommodation', 'hostel_complaint', '{"block": "C"}', '{c_acc_warden_c}', 1, 20, 'Contact if not fixed in 48 hours'),
  ('r_acc_10', 'accommodation', 'hostel_complaint', '{"block": "GH"}', '{c_acc_warden_gh}', 1, 20, 'Contact if not fixed in 48 hours'),
  ('r_acc_13', 'accommodation', 'hostel_complaint', '{}', '{c_acc_chief_rector}', 2, 10, 'For complaints not fixed by the warden'),
  ('r_acc_20', 'accommodation', 'room_change', '{}', '{c_acc_chief_rector}', 1, 100, NULL),
  ('r_acc_21', 'accommodation', 'hostel_safety', '{}', '{c_acc_chief_rector,c_emg_security}', 1, 1, NULL),
  ('r_acc_22', 'accommodation', 'off_campus', '{}', '{c_acc_chief_rector}', 1, 100, 'The hostel office keeps a list of verified PGs');
-- No rules for finance.refund on purpose: tests the "not sure" fallback.

INSERT INTO slot_definitions (domain, sub_category, slot_name, question_text, quick_replies, required, ask_order) VALUES
  ('health', 'general_illness', 'duration', 'How long have you been feeling this way?', '[{"label":"Since today","value":"today"},{"label":"1 to 3 days","value":"1_3_days"},{"label":"More than 3 days","value":"more_than_3_days"}]', true, 1),
  ('health', 'general_illness', 'severity', 'Is it getting worse, or are there other symptoms?', '[{"label":"About the same","value":"stable"},{"label":"Getting worse","value":"worse"},{"label":"Other symptoms too","value":"other_symptoms"}]', true, 2),
  ('health', 'injury', 'can_move', 'Can you move or put weight on it?', '[{"label":"Yes","value":"yes"},{"label":"No","value":"no"}]', true, 1),
  ('health', 'specialist', 'specialty', 'What kind of problem is it?', '[{"label":"Skin","value":"skin"},{"label":"Eyes","value":"eyes"},{"label":"Teeth","value":"teeth"},{"label":"Ear, nose or throat","value":"ent"},{"label":"Bones or joints","value":"bones"}]', true, 1),
  ('mental_wellbeing', 'stress', 'cause', 'What is causing most of the stress?', '[{"label":"Exams","value":"exams"},{"label":"Workload","value":"workload"},{"label":"Family","value":"family"},{"label":"Money","value":"money"},{"label":"Something else","value":"other"}]', true, 1),
  ('mental_wellbeing', 'stress', 'duration', 'How long has this been going on?', '[{"label":"A few days","value":"few_days"},{"label":"A few weeks","value":"few_weeks"},{"label":"Months","value":"months"}]', true, 2),
  ('mental_wellbeing', 'anxiety_low_mood', 'duration', 'How long has this been going on?', '[{"label":"A few days","value":"few_days"},{"label":"A few weeks","value":"few_weeks"},{"label":"Months","value":"months"}]', true, 1),
  ('mental_wellbeing', 'anxiety_low_mood', 'impact', 'Is it affecting your sleep or classes?', '[{"label":"Sleep","value":"sleep"},{"label":"Classes","value":"classes"},{"label":"Both","value":"both"},{"label":"Neither","value":"neither"}]', true, 2),
  ('mental_wellbeing', 'loneliness', 'year', 'Which year are you in?', '[{"label":"1st year","value":"1"},{"label":"2nd year","value":"2"},{"label":"3rd year","value":"3"},{"label":"4th year","value":"4"}]', true, 1),
  ('finance', 'payment_failed', 'mode', 'How did you pay?', '[{"label":"UPI","value":"upi"},{"label":"Net banking","value":"netbanking"},{"label":"Card","value":"card"},{"label":"Bank challan","value":"bank_challan"}]', true, 1),
  ('finance', 'payment_failed', 'when', 'When did you pay?', '[{"label":"Today","value":"today"},{"label":"1 to 3 days ago","value":"1_3_days"},{"label":"More than 3 days ago","value":"more_than_3_days"}]', true, 2),
  ('finance', 'cannot_pay', 'year', 'Which year are you in?', '[{"label":"1st year","value":"1"},{"label":"2nd year","value":"2"},{"label":"3rd year","value":"3"},{"label":"4th year","value":"4"}]', true, 1),
  ('finance', 'cannot_pay', 'check_schemes', 'Want me to check scholarships you might qualify for?', '[{"label":"Yes, check","value":"yes"},{"label":"No, just give contacts","value":"no"}]', true, 2),
  ('finance', 'refund', 'refund_type', 'What is the refund for?', '[{"label":"Caution deposit","value":"caution_deposit"},{"label":"Excess fee","value":"excess_fee"},{"label":"Hostel fee","value":"hostel"}]', true, 1),
  ('finance', 'scholarship', 'year', 'Which year are you in?', '[{"label":"1st year","value":"1"},{"label":"2nd year","value":"2"},{"label":"3rd year","value":"3"},{"label":"4th year","value":"4"}]', true, 1),
  ('finance', 'scholarship', 'category', 'Which category applies to you?', '[{"label":"General","value":"general"},{"label":"OBC","value":"obc"},{"label":"SC","value":"sc"},{"label":"ST","value":"st"},{"label":"EWS","value":"ews"}]', true, 2),
  ('finance', 'scholarship', 'income_range', 'Your annual family income?', '[{"label":"Below 2 lakh","value":"below_2l"},{"label":"2 to 4 lakh","value":"2l_4l"},{"label":"4 to 6 lakh","value":"4l_6l"},{"label":"6 to 8 lakh","value":"6l_8l"},{"label":"Above 8 lakh","value":"above_8l"}]', true, 3),
  ('finance', 'scholarship', 'percentage', 'Your percentage in your last exam? Just type the number.', '[]', false, 4),
  ('academics', 'exam_issue', 'issue', 'What happened?', '[{"label":"Missed an exam","value":"missed_exam"},{"label":"Exam clash","value":"clash"},{"label":"Hall ticket problem","value":"hall_ticket"},{"label":"Seating problem","value":"seating"}]', true, 1),
  ('academics', 'exam_issue', 'dept', 'Which department are you in?', '[{"label":"Computer Engineering","value":"comp"},{"label":"Mechanical Engineering","value":"mech"},{"label":"Electronics and Telecommunication","value":"extc"},{"label":"Commerce","value":"comm"},{"label":"Arts","value":"arts"}]', true, 2),
  ('academics', 'faculty_issue', 'dept', 'Which department are you in?', '[{"label":"Computer Engineering","value":"comp"},{"label":"Mechanical Engineering","value":"mech"},{"label":"Electronics and Telecommunication","value":"extc"},{"label":"Commerce","value":"comm"},{"label":"Arts","value":"arts"}]', true, 1),
  ('academics', 'attendance', 'dept', 'Which department are you in?', '[{"label":"Computer Engineering","value":"comp"},{"label":"Mechanical Engineering","value":"mech"},{"label":"Electronics and Telecommunication","value":"extc"},{"label":"Commerce","value":"comm"},{"label":"Arts","value":"arts"}]', true, 1),
  ('accommodation', 'hostel_complaint', 'complaint_type', 'What is the problem?', '[{"label":"Electrical","value":"electrical"},{"label":"Water","value":"water"},{"label":"Food","value":"food"},{"label":"Wi-Fi","value":"wifi"},{"label":"Cleanliness","value":"cleanliness"},{"label":"Furniture","value":"furniture"}]', true, 1),
  ('accommodation', 'hostel_complaint', 'block', 'Which block are you in?', '[{"label":"Block A","value":"A"},{"label":"Block B","value":"B"},{"label":"Block C","value":"C"},{"label":"Block D","value":"D"},{"label":"Girls Hostel","value":"GH"}]', true, 2),
  ('accommodation', 'room_change', 'block', 'Which block are you in now?', '[{"label":"Block A","value":"A"},{"label":"Block B","value":"B"},{"label":"Block C","value":"C"},{"label":"Block D","value":"D"},{"label":"Girls Hostel","value":"GH"}]', true, 1),
  ('accommodation', 'off_campus', 'gender', 'Which type of place?', '[{"label":"Boys","value":"boys"},{"label":"Girls","value":"girls"},{"label":"Any","value":"any"}]', true, 1),
  ('accommodation', 'off_campus', 'budget', 'Your monthly budget?', '[{"label":"Under Rs 6,000","value":"under_6000"},{"label":"Rs 6,000 to 10,000","value":"6000_10000"},{"label":"Above Rs 10,000","value":"above_10000"}]', true, 2);

INSERT INTO helplines (id, name, number, available, scope, show_for, display_order, is_real) VALUES
  ('hl_campus_counsellor', 'Northfield 24x7 Counsellor Line', '+91 20 4000 1299', '24x7', 'campus', 'crisis', 1, false),
  ('hl_campus_security', 'Campus Security', '+91 20 4000 1998', '24x7', 'campus', 'crisis', 2, false),
  ('hl_campus_ambulance', 'Campus Ambulance', '+91 20 4000 1999', '24x7', 'campus', 'medical', 1, false),
  ('hl_telemanas', 'Tele-MANAS', '14416', '24x7', 'national', 'crisis', 3, true),
  ('hl_emergency', 'Emergency', '112', '24x7', 'national', 'crisis', 4, true),
  ('hl_antiragging', 'National Anti-Ragging Helpline', '1800-180-5522', '24x7', 'national', 'ragging', 1, true),
  ('hl_unverified', 'Unverified Line', '00000', '24x7', 'national', 'crisis', 5, false);

INSERT INTO schemes (id, name, type, benefit, max_family_income, min_percentage, allowed_categories, allowed_years, deadline, documents_needed, apply_contact_id) VALUES
  ('s_merit_means', 'Northfield Merit-cum-Means Scholarship', 'scholarship', '50% tuition waiver', 600000, 75, NULL, NULL, '2027-01-31', 'Income certificate, last marksheet', 'c_fin_scholarship_cell'),
  ('s_first_gen', 'First-Gen Learner Grant', 'grant', 'Rs 25,000 per year', 400000, 60, NULL, '{1}', '2027-01-31', 'Parents'' education declaration', 'c_fin_scholarship_cell'),
  ('s_state_reserved', 'State Post-Matric Scholarship (mock)', 'scholarship', 'Full tuition', 250000, NULL, '{sc,st}', NULL, '2027-01-20', 'Caste certificate, income certificate', 'c_fin_scholarship_cell'),
  ('s_topper', 'Department Topper Award', 'scholarship', 'Rs 15,000 one time', NULL, 85, NULL, '{2,3,4}', '2027-02-15', 'Last marksheet', 'c_fin_scholarship_cell'),
  ('s_installment', 'Fee Installment Plan', 'installment', 'Pay in 2 parts', NULL, NULL, NULL, NULL, '2027-01-15', 'Fee receipt', 'c_fin_accounts_officer');

INSERT INTO key_dates (id, title, type, date, end_date, details, applies_to, updated_at) VALUES
  ('d_fee_01', 'Semester 2 fee deadline', 'fee', '2027-01-15', NULL, 'A late fee of Rs 500 applies from 16 January.', 'all', '2026-12-01'),
  ('d_fee_02', 'Hostel fee deadline', 'fee', '2027-01-20', NULL, 'Pay at the Fee Desk or online.', 'all', '2026-12-01'),
  ('d_exam_01', 'End-semester exams', 'exam', '2027-01-04', '2027-01-22', 'The timetable is on the notice board.', 'all', '2026-12-01'),
  ('d_hol_01', 'Winter break', 'holiday', '2026-12-23', '2027-01-01', NULL, 'all', '2026-12-01'),
  ('d_evt_01', 'Exam stress workshop', 'event', '2026-12-18', NULL, 'Free, at the Counselling Centre at 4 pm.', 'all', '2026-12-01');

INSERT INTO exam_schedule (dept_code, year, semester, subject, exam_date, start_time, end_time, venue) VALUES
  ('comp', 2, 3, 'Data Structures', '2027-01-04', '10:00', '13:00', 'Hall 1'),
  ('comp', 2, 3, 'Discrete Mathematics', '2027-01-06', '10:00', '13:00', 'Hall 1'),
  ('comp', 1, 1, 'Engineering Mathematics I', '2027-01-05', '14:00', '17:00', 'Hall 2'),
  ('mech', 2, 3, 'Thermodynamics', '2027-01-05', '10:00', '13:00', 'Hall 3');

INSERT INTO timetables (dept_code, year, division, day, start_time, end_time, subject, faculty, room) VALUES
  ('comp', 1, 'A', 'Mon', '09:00', '10:00', 'Engineering Mathematics I', 'Prof. Rao', 'E1-101'),
  ('comp', 1, 'A', 'Mon', '10:00', '11:00', 'Engineering Physics', 'Prof. Shah', 'E1-102'),
  ('comp', 1, 'A', 'Tue', '09:00', '10:00', 'Programming in C', 'Prof. Iyer', 'E1-Lab1');

INSERT INTO nearby_hostels (id, name, gender, distance_km, rent_min, rent_max, facilities, phone, maps_url) VALUES
  ('h_01', 'Sunrise Girls PG', 'girls', 0.5, 4500, 5500, 'Meals, Wi-Fi', '+91 98000 00001', 'https://www.google.com/maps/search/?api=1&query=Sunrise+Girls+PG'),
  ('h_02', 'Pearl Girls Residency', 'girls', 1.2, 5000, 6500, 'Meals, laundry', '+91 98000 00002', 'https://www.google.com/maps/search/?api=1&query=Pearl+Girls+Residency'),
  ('h_03', 'Lotus Girls Hostel', 'girls', 0.8, 8000, 10000, 'AC rooms', '+91 98000 00003', 'https://www.google.com/maps/search/?api=1&query=Lotus+Girls+Hostel'),
  ('h_04', 'Shanti Residency', 'boys', 0.4, 4000, 5000, 'Meals', '+91 98000 00004', 'https://www.google.com/maps/search/?api=1&query=Shanti+Residency');

INSERT INTO health_providers (id, name, specialty, type, distance_km, phone, hours, maps_url, student_note) VALUES
  ('hp_01', 'Campus Health Centre', 'general', 'campus', 0.0, '+91 20 4000 1101', 'Mon to Sat, 9 am to 5 pm', NULL, 'Free with student ID'),
  ('hp_02', 'City Care Hospital', 'orthopaedic, emergency', 'tie_up_hospital', 2.0, '+91 20 4000 1150', '24x7', 'https://www.google.com/maps/search/?api=1&query=City+Care+Hospital', '20% discount for students'),
  ('hp_03', 'Clear Skin Clinic', 'dermatology', 'clinic', 1.5, '+91 98000 00010', 'Mon to Sat, 10 am to 7 pm', 'https://www.google.com/maps/search/?api=1&query=Clear+Skin+Clinic', NULL);
