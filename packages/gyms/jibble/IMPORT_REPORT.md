# Import report — jibble

Written by `gymctl import-mcp`. It records what was read, what was decided automatically and what a person
decided in `import.json` / `tools/handlers.py`. Re-running the import rewrites this file.

## Summary

- Tools: **65**
- Tables: **21**
- Seed databases: **3** (`db_1770802143450_yd5p1ll7r`, `db_1770802245091_s9zjb3ep8`, `db_1772521678310_yrhldjydk`)
- Bound auto (high): **3**
- Bound auto (medium): **6**
- Bound configured: **28**
- Bound handler: **28**
- Unresolved: **0**
- Tool tests on the default database: **209 passed, 0 failed, 0 skipped** (209 cases)

## Seed databases

| Id | Name | Exported | Latest record | Rows | Tables |
|---|---|---|---|---:|---:|
| `db_1770802143450_yd5p1ll7r` | jibble_seed_2_11_26 | 2026-02-11 09:29:18 | 2026-01-19 22:01:02 | 3,723 | 21 |
| `db_1770802245091_s9zjb3ep8` | jibble_seed_1_2_11_26 | 2026-02-11 09:31:20 | 2026-01-19 22:07:43 | 3,548 | 21 |
| `db_1772521678310_yrhldjydk` | jibble_seed_3_3_26 | 2026-03-03 07:08:51 | 2026-03-03 20:27:30 | 3,519 | 21 |

## Table layout (inferred)

`i` whole number, `n` number, `b` true/false, `ts` time stamp, `d` date, `j` JSON, `→` reference, `!` unique, `++` numbered automatically.

```
organizations [1/1/1] pk=id :: id, name, status, created_at:ts, updated_at:ts, face_recognition_model_id, IFormatSettings_Units, IFormatSettings_TimeFormat, IFormatSettings_DurationFormat, ICultureSettings_TimeZone, IOnboardingProgress_Kiosk:i, IOnboardingProgress_People:i, IOnboardingProgress_Completed:b, IOnboardingProgress_Locations:i, IOnboardingProgress_Activities:i, IOnboardingProgress_WorkSchedule:i, IOnboardingProgress_WelcomePresented:i, IOnboardingProgress_TimeTrackingRules:i, IOnboardingProgress_OrganizationProfile:i, IOnboardingSettings_Referer, IOnboardingSettings_Industry, IOnboardingSettings_PhoneCode, IOnboardingSettings_CompanySize, IOnboardingSettings_PhoneNumber, IOnboardingSettings_RefererName, IOnboardingSettings_IndustryName, IOnboardingSettings_FirstMonth, IOnboardingSettings_CountryCode, IOnboardingSettings_RoundClockTimes, IOnboardingSettings_FirstDayOfWeek, IOnboardingSettings_Objectives:j, IGeneralTimeSettings_Preset, ITrackingSettings_AllowTracking:i, IScheduleSettings_ClockOutAfterEnd:i, IScheduleSettings_ClockInAfterStart:i, IScheduleSettings_ClockOutBeforeEnd:i, IScheduleSettings_ClockInBeforeStart:i, ISubscriptionSettings_TrialStarted:i, IClientBillingSettings_CurrencyCode, ITimeTrackingSettings_AllowedDevices:j, ITimeTrackingSettings_IsOfflineAllowed:b, ITimeTrackingSettings_IsSelfieRequired:b, ITimeTrackingSettings_AutomaticOutDelay, ITimeTrackingSettings_AutomaticOutAtTime, ITimeTrackingSettings_IsActivityRequired:b, ITimeTrackingSettings_IsLocationRequired:b, ITimeTrackingSettings_VerificationMethod, ITimeTrackingSettings_IsAreaRestrictionEnabled:b, ITimeTrackingSettings_IsEditTimeEntriesAllowed:b, ITimeTrackingSettings_UnusualBehaviourReaction, ITimeTrackingSettings_ForbidSettingAutoClockOut:i, ITimeTrackingSettings_DeviceLockEnabled:b, ITimeTrackingSettings_TrackLocationActivity:i, ITimeTrackingSettings_IsProjectRequired:b, ICalculationSettings_TimeSheetTimeZone, IExportSettings_PayrollPandaFormatEnabled:b, IReminderSettings_AutoClockOutReminderTime, IReminderSettings_LocationLeaveAutoClockOut:i, IReminderSettings_NotifyAboutTimeClockAlerts:i, IReminderSettings_NotifyAboutApprovalRequests:i, IReminderSettings_NotifyAboutSuspiciousActivity:i, IReminderSettings_ClockOutBeforeAndAfterEndTime:i, IReminderSettings_ClockInBeforeAndAfterStartTime:i, IReminderSettings_NotifyAboutTimeEntryAdjustments:i, IReminderSettings_EndBreakBeforeAndAfterEndTime:i, IReminderSettings_NotifyAboutSuspiciousLocationActivity:i, IScreenshotSettings_IsScreenshotRequired:b, odata_etag
roles [3/3/3] pk=id :: id, name
locations [15/12/16] pk=id :: id, organizationId→organizations, name, code, address, status, geoFenceRadius:i, geoFenceUnits, coordinates:j, createdAt:ts, updatedAt:ts, odata_etag
calendars [100/100/100] pk=id :: id, name
time_off_policies [20/14/16] pk=id :: id, name, compensation, kind, status, organizationId→organizations, createdAt:ts, updatedAt:ts, odata_etag, accrualSettings:j, balanceRules:j, timeOffPolicyUnits:j
pay_period_definitions [100/100/100] pk=id :: id, organizationId→organizations, name, cycle, startAtDayOfWeek, startFromDate:d, startAtDayNumberFirst:i, startAtDayNumberSecond:i, default:b, createdAt:ts, updatedAt:ts
activities [100/100/100] pk=id :: id, name, code, description, color, organizationId→organizations, createdAt:ts, updatedAt:ts, status, odata_etag
holidays [1500/1600/1400] pk=id :: id, calendarId→calendars, name, date:d, status, isShortDay:b, rules, createdAt:ts, updatedAt:ts
positions [50/50/50] pk=id :: id, name, description, status, organizationId→organizations, odata_etag
schedules [11/11/11] pk=id :: id, name, workArrangement, default:b, breaksType, organizationId→organizations, weeklyHours:n, excludeEarlyClockIn:i, createdAt:ts, updatedAt:ts, daySchedules:j, autoDeductions:j, breaks:j, locations:j, overtime:j
kiosks [18/15/18] pk=id :: id, name, masterPinCode, organizationId→organizations, locationId→locations, createdAt:ts, updatedAt:ts, odata_etag
clients [11/7/5] pk=id :: id, name, code, organizationId→organizations, status, createdAt:ts, updatedAt:ts
projects [100/100/100] pk=id :: id, name, clientId→clients, locationId→locations, status
people [50/50/50] pk=id :: id, email!, code, fullName, role, roleId→roles, preferredName, status, pinCode, phoneNumber, countryCode, joinDate:ts, invitedAt:ts, removedAt:ts, workStartDate:ts, latestTimeEntryTime:ts, organizationId→organizations, overriddenProperties:j, calendarId→calendars, scheduleId→schedules, createdAt:ts, updatedAt:ts, groupId→groups, positionId→positions, userId, hasEmbeddings:b, nfcToken, static_token, projects:j, workTypes:j, managers:j, unitTimeOffPolicies:j, picture, managedUnits:j, kiosks:j, IPersonSetting_SendInviteEmail:i, IPersonSetting_BillableRate:n, IPersonSetting_OnboardingInProgress:i, IPersonSetting_AccountVerified:b, IFaceDataSettings_Embeddings:j, IReminderNotificationSettings_Channels:j, IReportNotificationSettings_Channels:j, IReportNotificationSettings_SendNotificationWhenLongExportFinished:i, IReportNotificationSettings_LongReportExportThresholdInSec:i, IReportSettings_YourDailyAttendanceTime, IReportSettings_YourWeeklyActivityDay, IReportSettings_DailyTeamAttendanceTime, IReportSettings_WeeklyTeamActivityDay, ITimeOffNotificationSettings_NotifyAboutMyTimeOffRequests:i, ITimeOffNotificationSettings_MembersTimeOffNotificationOption, ICalculationSettings_TimeSheetTimeZone, ICultureSettings_TimeZone, ILocalizationSettings_CultureCode, created_at:ts, updated_at:ts, odata_etag
groups [16/14/18] pk=id :: id, name, organizationId→organizations, calendarId→calendars, scheduleId→schedules, status, overriddenProperties:j, IGeneralTimeSettings_Preset, IScheduleSettings_ClockInAfterStart, IScheduleSettings_ClockOutBeforeEnd, ITimeTrackingSettings_AutomaticOutDelay, ITimeTrackingSettings_IsOfflineAllowed, ITimeTrackingSettings_IsSelfieRequired, ITimeTrackingSettings_IsLocationRequired, ITimeTrackingSettings_IsActivityRequired, ITimeTrackingSettings_IsAreaRestrictionEnabled, ITimeTrackingSettings_IsEditTimeEntriesAllowed, ITimeTrackingSettings_VerificationMethod, ITimeTrackingSettings_UnusualBehaviourReaction, ITimeTrackingSettings_AllowedDevices_odata_type, ITimeTrackingSettings_AllowedDevices:j, ITrackingSettings_AllowTracking, locations:j, projects:j, workTypes:j, activities:j, managers:j, firstApprovers:j, secondApprovers:j, createdAt:ts, updatedAt:ts, odata_etag
time_off_intervals [751/722/745] pk=id :: id, policyId→time_off_policies, personId→people, organizationId→organizations, kind, startDate:d, endDate:d, startTime, endTime, status, note, duration:i, holidays:j, createdAt:ts, updatedAt:ts, odata_etag
kiosk_people [239/207/209] pk=kiosk_id,person_id :: kiosk_id→kiosks, person_id→people
time_entry [500/280/418] pk=id :: id, personId→people, organizationId→organizations, type, time:ts, localTime:ts, belongsToDate:d, projectId→projects, activityId→activities, clientId→clients, groupId→groups, locationId→locations, scheduleId→schedules, note, coordinates:j, address, clientType, platform:j, autoClockOutTime, durationSeconds:n, billableRate:n, billableAmount:n, status, createdAt:ts, updatedAt:ts
hour_entries [100/100/100] pk=id :: id, personId→people, organizationId→organizations, date:d, durationSeconds:i, activityId→activities, projectId→projects, locationId→locations, note, status, createdAt:ts, updatedAt:ts
pay_period_summaries [31/50/50] pk=id :: id, personId→people, scheduleId→schedules, startDate:d, endDate:d, start:ts, end:ts, trackedTimeSeconds:i, regularTimeSeconds:i, overtimeSeconds:i, timeOffSeconds:i, status, locked:b, createdAt:ts, updatedAt:ts
export_logs [7/12/9] pk=id :: id, personId→people, organizationId→organizations, name, fileName, createdOn:ts, fileSizeBytes:i, mimeType, status, requestParametersHashId, jobId
```

## Tools

| Tool | How | What it does |
|---|---|---|
| `add_holiday` | auto (high) | create holidays: set name, date, calendarId |
| `add_person_to_project` | handler | handler add_person_to_project |
| `add_project` | configured | create projects: set name, clientId, locationId; defaults {"status": "ACTIVE"} |
| `approve_reject_cancel_time_off_request` | configured | action time_off_intervals: by id=time_off_id; set status |
| `archive_person` | handler | action people: by id; ignore status; when {"status": ["ACTIVE", "PENDING_INVITATION"]}; set {"status": "REMOVED", "removedAt": "$now"} |
| `assign_position_to_member` | configured | action people: by id=memberId; set positionId |
| `change_pay_period_status` | handler | handler change_pay_period_status |
| `change_project_client_to_null` | configured | action projects: by clientId, id=projectId; set {"clientId": "$null"} |
| `change_users_role` | handler | handler change_users_role |
| `check_projects` | configured | list projects |
| `check_projects_with_client_and_location_details` | configured | list projects: expand expand |
| `clock_in_basic` | handler | handler clock_in_basic |
| `clock_in_with_auto_out` | handler | handler clock_in_with_auto_out |
| `clock_in_with_location` | handler | handler clock_in_with_location |
| `clock_out` | handler | handler clock_out |
| `create_activity` | configured | create activities: set name, code, description, color, status; defaults {"status": "ACTIVE", "organizationId": "$principal.organizationId"} |
| `create_client` | configured | create clients: set name, id←client_id; defaults {"organizationId": "$principal.organizationId"} |
| `create_group` | configured | create groups: set name; defaults {"status": "ACTIVE", "organizationId": "$principal.organizationId"} |
| `create_kiosk` | handler | create kiosks: set locationId, name, masterPinCode, organizationId; children people; defaults {"organizationId": "$principal.organizationId"} |
| `create_location` | configured | create locations: set name, code, address, status, geoFence:fields, coordinates; defaults {"status": "ACTIVE", "organizationId": "$principal.organizationId"} |
| `create_person` | handler | create people: set id, email, fullName, role; ignore SendInviteEmail; defaults {"role": "Member", "organizationId": "$principal.organizationId"} |
| `create_position` | configured | create positions: set name, description, organizationId; defaults {"status": "ACTIVE", "organizationId": "$principal.organizationId"} |
| `create_schedule` | handler | create schedules: set name, workArrangement, daySchedules, breaksType, breaks; defaults {"default": false, "excludeEarlyClockIn": 0, "organizationId": "$principal.organizationId"} |
| `create_time_off_request` | handler | create time_off_intervals: set kind, personId, policyId, startDate, endDate, startTime, endTime, note; defaults {"status": "PENDING", "organizationId": "$principal.organizationId"} |
| `delete_location` | auto (high) | delete locations: by id=location_id |
| `delete_person` | handler | delete people: by id; cascade ["kiosk_people.person_id", "time_entry.personId", "hour_entries.personId", "time_off_intervals.personId", "pay_period_summaries.personId", "export_logs.personId"] |
| `delete_time_entry` | handler | action time_entry: by id=timeEntryId; ignore status; when {"status": "ACTIVE"}; set {"status": "ARCHIVED"} |
| `edit_position` | auto (high) | update positions: set name, description, organizationId, status; by id=positionId |
| `edit_time_off_request` | handler | update time_off_intervals: by id=time_off_id; set kind, personId, policyId, startDate, endDate, startTime, endTime, note |
| `get_activities` | configured | list activities: select select; odata_filter filter_param |
| `get_approval_configurations` | configured | list pay_period_definitions |
| `get_calendars` | auto (medium) | list calendars: select select |
| `get_clients` | auto (medium) | list clients |
| `get_current_totals` | handler | handler get_current_totals |
| `get_groups` | auto (medium) | list groups: select select |
| `get_holidays_from_calendar` | configured | list holidays: odata_filter filter; total count; offset skip; size top; select select |
| `get_kiosk` | configured | get kiosks: by id=kiosk_id; expand expand |
| `get_latest_time_entry` | handler | handler get_latest_time_entry |
| `get_locations` | configured | list locations: odata_filter filter; select select |
| `get_organizations` | auto (medium) | list organizations |
| `get_pay_period_details` | handler | handler get_pay_period_details |
| `get_pay_period_summary` | configured | list pay_period_summaries: total count; offset skip; size top; odata_filter filter |
| `get_people` | configured | list people: select select; expand expand; odata_filter filter; total count; offset skip; size top; odata_orderby orderBy |
| `get_positions` | auto (medium) | list positions |
| `get_recent_activities` | handler | handler get_recent_activities |
| `get_recent_projects` | handler | handler get_recent_projects |
| `get_roles` | configured | list roles: odata_filter filter; select select |
| `get_schedules` | auto (medium) | list schedules |
| `get_time_off_policies` | configured | list time_off_policies: odata_filter filter |
| `get_time_offs` | configured | list time_off_intervals: total count; expand expand; odata_filter filter; odata_orderby orderby; offset skip; size top; select select |
| `get_timesheets` | handler | handler get_timesheets |
| `get_timesheets_summary` | handler | handler get_timesheets_summary |
| `get_tracked_time_report` | handler | handler get_tracked_time_report |
| `list_hour_entries` | configured | list hour_entries: total count; expand expand; odata_filter filter; odata_orderby orderby; offset skip; size top; select select |
| `list_people_clocked_in` | handler | list people: odata_filter filter; select select |
| `list_people_with_recent_activities` | handler | handler list_people_with_recent_activities |
| `list_time_entries` | configured | list time_entry: total count; expand expand; odata_filter filter; odata_orderby orderby; offset skip; size top; select select |
| `remove_holiday` | configured | delete holidays: by id=holiday_id |
| `start_attendance_report_export` | handler | handler start_attendance_report_export |
| `update_activity` | configured | update activities: by id=activityId; set name, code, description, color, status |
| `update_group` | configured | update groups: by id=group_id; set name |
| `update_location` | configured | update locations: set name, code, address, status, geoFence:fields, coordinates; by id=location_id |
| `update_person` | handler | update people: by id; set fullName, preferredName, email, phoneNumber, countryCode, groupId, scheduleId, status; ignore locations |
| `update_schedule` | handler | update schedules: by id=schedule_id; set name, workArrangement, daySchedules, breaksType, breaks |
| `update_time_entry` | configured | update time_entry: by id=timeEntryId; set activityId, note; when {"status": "ACTIVE"} |
