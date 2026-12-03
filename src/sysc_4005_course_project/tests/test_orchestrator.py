import pytest
import inquirer as iq

# Not named test_* so pytest does not collect it: it waits for keyboard input.
def run_test_menu():
    choices = [
        'TEST CONFIG',
        'TEST GATE',
        'TEST MODEL',
        'TEST RANDOM GENERATION',
        'TEST SEEDING',
        'EXIT'
    ]

    questions = [
        iq.List(
            'choice',
            message='Select a test suite:',
            choices=choices
        )
    ]

    answers = iq.prompt(questions)

    if answers:
        if answers['choice'] == 'TEST CONFIG':
            pytest.main(['src/sysc_4005_course_project/tests/test_config.py'])
            return run_test_menu()
        
        elif answers['choice'] == 'TEST GATE':
            pytest.main(['src/sysc_4005_course_project/tests/test_gate.py'])
            return run_test_menu()

        elif answers['choice'] == 'TEST MODEL':
            pytest.main(['src/sysc_4005_course_project/tests/test_model.py'])
            return run_test_menu()
        
        elif answers['choice'] == 'TEST RANDOM GENERATION':
            pytest.main(['src/sysc_4005_course_project/tests/test_random_generation.py'])
            return run_test_menu()
        
        elif answers['choice'] == 'TEST SEEDING':
            pytest.main(['src/sysc_4005_course_project/tests/test_seeding.py'])
            return run_test_menu()
        
        elif answers['choice'] == 'EXIT':
            print("RETURNING TO HOME OPTIONS.")

        else:
            print("BAD ANSWER GIVEN. RETURNING TO HOME OPTIONS.")
            
    else:
        print("NO ANSWER GIVEN. RETURNING TO HOME OPTIONS.")
