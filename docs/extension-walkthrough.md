# Placement Copilot walkthrough

This starts with the extension already installed. The screenshots show the live Chrome extension connected to AWS and use **Blue Kite Robotics**, a fictional employer.

## 1. Open and review a notice

1. In RecruitSage, open a placement notice you can access. Click the floating **Placement Copilot** button or the extension icon in the Chrome toolbar.
2. If Chrome shows the first-run data disclosure, review it and choose **Agree and continue** if you want to proceed. The **Online** indicator shows that the backend is reachable.
3. Click **Auto-Fill** to pull the company, role, and other notice fields into the placement brief. If the cached values are generic, click **Auto-Fill** again and verify the company and role against the notice.
4. To try the workflow outside RecruitSage, enter the company, role, and skills manually. You can also expand **Upload PDF Notice or Offer Letter (Optional)**, choose a PDF with selectable text, and review the extracted fields. Use fictional or redacted material for the walkthrough.

![Placement brief with the fictional company, role, and skills](../assets/walkthrough/01-placement-brief.jpg)

## 2. Run the analysis

Click **Analyze Company**. The report displays the provider, summary, and report tabs. The accuracy check shown in the extension comes from the app’s evaluator for that report. The [labeled benchmark results](eval-report.md) record separately measured extraction quality.

![Company analysis showing the Gemini provider and report tabs](../assets/walkthrough/02-company-analysis.jpg)

## 3. Explore the tabs

### Salary

Compare the stated package with estimated take-home pay, base salary, variable compensation, and bond terms. The fictional notice did not state compensation, so this report shows gaps. Check any figures against the actual notice.

![Salary tab with missing compensation shown](../assets/walkthrough/03-salary.jpg)

### Last Year Hiring

Look for matching campus visits and past hiring statistics. This fictional employer has no campus records.

![Last Year Hiring tab showing no matching campus records](../assets/walkthrough/04-campus-hiring.jpg)

### Prep Guide

Review preparation topics and interview questions. The tab distinguishes campus database questions from web research. This sample returned no past questions.

![Prep Guide with the campus and web question filters](../assets/walkthrough/05-prep-guide.jpg)

### Culture

Review available ratings, work-life balance, and employee sentiment. The fictional employer has no review evidence in this run.

![Culture tab showing unavailable ratings and reviews](../assets/walkthrough/06-culture.jpg)

### Alumni

Open the role or company-specific Thapar alumni search. The link starts an external search and does not confirm that a matching alumnus exists.

![Alumni tab with a Thapar-filtered search](../assets/walkthrough/07-alumni.jpg)

### Red Flags

Review warnings and verify contract terms independently. In this example the report detected no specific warnings.

![Red Flags tab with the fictional report’s result](../assets/walkthrough/08-red-flags.jpg)

### Ask AI

Ask a follow-up about the current report. For this sample, asking which two programming languages to practice returned **Python and C**. The longer first response in the screenshot ended mid-sentence.

![Ask AI showing a question and the Gemini answer](../assets/walkthrough/09-ask-ai.jpg)
