# Contributing to Awesome Tech Jobs India

Thanks for helping people find work.

## Add a company in the browser

1. Star this repository, and please follow the author, [karthikrshet](https://github.com/karthikrshet). Then open your pull request. Pull requests are merged only after the star.
2. Find the board and the id in the address of any job of the company. The [README](README.md#add-a-company) has a table for this.
3. [Open companies.json for editing](https://github.com/karthikrshet/awesome-tech-jobs-india/edit/main/companies.json) and add one line in the order of the alphabet:

   ```json
   {"name": "Acme", "board": "greenhouse", "id": "acme"},
   ```

4. Press **Commit changes**, then **Propose changes**, then **Create pull request**. Use the title `Add Acme`.
5. Wait for the check. It reads the board and tells you what it found. If it is red, open it to read what needs a fix.

## Add a company from the command line

Fork this repository on GitHub first. Then:

```bash
git clone https://github.com/YOUR-NAME/awesome-tech-jobs-india
cd awesome-tech-jobs-india
git checkout -b add-acme
# add one line to companies.json
python3 scripts/jobs.py check --new-since main
git commit -am "Add Acme"
git push -u origin add-acme
```

Open the link that `git push` prints to create the pull request.

## Rules for a pull request

1. **Star this repository first.** Pull requests are merged only after the star. The star does not decide if a project is good enough: every one is reviewed by the same rules. Please also follow the author, [karthikrshet](https://github.com/karthikrshet), to see new lists and updates. That is a request, not a condition.
2. **Search first.** Look for the company in the README and in the open pull requests.
3. **One company per pull request,** with the title `Add Acme`. Do not change other entries in it.
4. **Say if it is yours,** or if you work for it. That is welcome, but it must be open.
5. **AI tools are fine,** but read and test what you send. You answer for it.
6. **Reply to the review.** A pull request without a reply for 30 days can be closed. You can open it again.

## Rules for the company

- It hires tech people in India, or remotely from anywhere.
- **It never asks applicants for money,** not for registration, training, a laptop or anything else.
- The jobs are real and open. No jobs that only collect resumes.
- The name of the employer is visible. No recruitment agencies that hide it.
- An unpaid internship says in its title that it is unpaid.
- Jobs do not shut people out because of caste, religion, gender, age, disability or where they come from.
- It does not ask for Aadhaar, PAN, bank details or passwords in an application.

## GitHub rules

Everyone here follows the [Acceptable Use Policies](https://docs.github.com/en/site-policy/acceptable-use-policies/github-acceptable-use-policies) and the [Community Guidelines](https://docs.github.com/en/site-policy/github-terms/github-community-guidelines) of GitHub. In short:

- **No spam.** No bulk pull requests, and no adverts in issues or comments.
- **No fake activity.** No bought stars, no fake accounts and no automated starring.
- **No false names.** Do not pretend to be a company, a maintainer or another person.
- **No private information** about other people.
- **Only share what you may share.** No stolen code, text, pictures or licence keys.
- **No malware,** and nothing that helps to attack people or systems.
- **Be respectful.** Criticise ideas, not people. No harassment and no discrimination.

Comments that break these rules are hidden or deleted. People who go on are blocked, and serious cases are reported to GitHub.

## Nobody can buy a place

No payment, gift or favour gets a company into this list, keeps it there or moves it up.

## What is checked before a merge

1. The star, the order of the alphabet and duplicates.
2. The board, which the automatic check reads once.
3. The website of the company, to see that the board belongs to it.

If something is missing, you get a comment that says what to change. After the fix, reply in the pull request and it is reviewed again.

## What gets removed

- Companies that ask for money, or that collect data without a real job. They are removed at once.
- Boards that no longer exist.
- Companies that break the GitHub rules.

If you see a fake job or a company that asks for money, [open an issue](https://github.com/karthikrshet/awesome-tech-jobs-india/issues/new/choose) and say what happened. Leave out private details about people.

## How a job gets into the list

The script [`scripts/jobs.py`](scripts/jobs.py) reads the public boards once a day. It keeps a job when the title is a tech job, the place is in India or the job is open to people anywhere, and it was posted in the last 90 days. The rules are simple word lists, so a job can land in the wrong section. Tell us when you see one, or improve the word lists and add the title to the tests:

```bash
python3 -m unittest discover -s tests
```

Do not edit the tables in README.md or jobs.json. Both are written again every day.
